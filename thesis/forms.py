from django import forms

from catalog.models import Lecturer
from config.atlas_forms import AtlasForm

from . import services as thesis_services
from .models import Council, CouncilMember, Milestone, ProgressReport

MB = 1024 * 1024

SLIDE_MAGIC = {
    "pdf": (b"%PDF",),
    "ppt": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
    "pptx": (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"),
}


def _check_file(f, exts, max_mb, magic=None):
    if not f:
        return f
    ext = f.name.rsplit(".", 1)[-1].lower() if "." in f.name else ""
    if ext not in exts:
        raise forms.ValidationError(f"Chỉ nhận tệp {', '.join('.' + e for e in exts)}.")
    if f.size > max_mb * MB:
        raise forms.ValidationError(f"Tệp quá {max_mb} MB.")
    if magic:
        signatures = (magic,) if isinstance(magic, bytes) else magic[ext]
        head = f.read(max(len(signature) for signature in signatures))
        f.seek(0)
        if not any(head.startswith(signature) for signature in signatures):
            raise forms.ValidationError("Nội dung tệp không đúng định dạng (đổi đuôi tệp không được).")
    return f


class SubmissionForm(AtlasForm, forms.Form):
    report = forms.FileField(label="Báo cáo đồ án (PDF, tối đa 30 MB)")
    slides = forms.FileField(label="Slide trình bày (PDF/PPTX, tối đa 30 MB)", required=False)
    source = forms.FileField(label="Mã nguồn (.zip, tối đa 50 MB)", required=False)
    source_url = forms.URLField(label="Hoặc liên kết kho mã nguồn (GitHub…)", required=False)
    note = forms.CharField(
        label="Ghi chú gửi giảng viên", required=False, max_length=2000, widget=forms.Textarea(attrs={"rows": 3})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["report"].widget.attrs["accept"] = ".pdf"
        self.fields["slides"].widget.attrs["accept"] = ".pdf,.pptx,.ppt"
        self.fields["source"].widget.attrs["accept"] = ".zip"

    def clean_report(self):
        return _check_file(self.cleaned_data["report"], ["pdf"], 30, magic=b"%PDF")

    def clean_slides(self):
        return _check_file(self.cleaned_data.get("slides"), ["pdf", "pptx", "ppt"], 30, magic=SLIDE_MAGIC)

    def clean_source(self):
        return _check_file(self.cleaned_data.get("source"), ["zip"], 50, magic=b"PK")

    def clean(self):
        data = super().clean()
        if not data.get("source") and not data.get("source_url"):
            raise forms.ValidationError("Nộp kèm mã nguồn: tệp .zip hoặc liên kết kho mã nguồn.")
        return data


def _lecturers():
    return Lecturer.objects.select_related("user").order_by("user__first_name", "user__last_name")


class CouncilForm(AtlasForm, forms.ModelForm):
    """Hội đồng + thành phần: 1 Chủ tịch, 1 Thư ký, 1 Phản biện, các Uỷ viên."""

    chair = forms.ModelChoiceField(_lecturers(), label="Chủ tịch", empty_label="Chọn giảng viên…")
    secretary = forms.ModelChoiceField(_lecturers(), label="Thư ký", empty_label="Chọn giảng viên…")
    reviewer = forms.ModelChoiceField(_lecturers(), label="Phản biện", empty_label="Chọn giảng viên…")
    others = forms.ModelMultipleChoiceField(
        _lecturers(), label="Uỷ viên", required=False, widget=forms.CheckboxSelectMultiple
    )

    class Meta:
        model = Council
        fields = ["name", "room", "date", "start_time", "minutes_per_student"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "start_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        label = lambda lec: f"{lec.academic_title} {lec}".strip()  # noqa: E731
        for f in ("chair", "secretary", "reviewer", "others"):
            self.fields[f].queryset = _lecturers()
            self.fields[f].label_from_instance = label
        if self.instance.pk:
            by_role = {}
            for m in self.instance.members.all():
                by_role.setdefault(m.role, []).append(m.lecturer)
            R = CouncilMember.Role  # noqa: N806
            for f, r in (("chair", R.CHAIR), ("secretary", R.SECRETARY), ("reviewer", R.REVIEWER)):
                if by_role.get(r):
                    self.initial[f] = by_role[r][0].pk
            self.initial["others"] = [lec.pk for lec in by_role.get(R.MEMBER, [])]

    def clean_room(self):
        return " ".join(self.cleaned_data["room"].split())

    def clean(self):
        data = super().clean()
        picked = [data.get("chair"), data.get("secretary"), data.get("reviewer"), *(data.get("others") or [])]
        picked = [p for p in picked if p]
        if len(picked) != len(set(picked)):
            raise forms.ValidationError("Mỗi giảng viên chỉ giữ một vai trò trong hội đồng.")
        if len(picked) < 3:
            raise forms.ValidationError("Hội đồng cần ít nhất 3 thành viên.")
        if self.instance.pk:  # GVHD không ngồi hội đồng chấm SV mình hướng dẫn
            advisors = set(self.instance.defenses.values_list("allocation__topic__lecturer_id", flat=True))
            clash = [p for p in picked if p.pk in advisors]
            if clash:
                raise forms.ValidationError(
                    f"{', '.join(map(str, clash))} đang hướng dẫn sinh viên trong hội đồng này — "
                    "chuyển sinh viên đó sang hội đồng khác trước."
                )
        if all(data.get(field) for field in ("date", "start_time", "minutes_per_student", "room")):
            reasons = thesis_services.schedule_conflict_reasons(
                data["date"],
                data["start_time"],
                data["minutes_per_student"],
                data["room"],
                [lecturer.pk for lecturer in picked],
                self.instance.defenses.count() if self.instance.pk else 0,
                self.instance.pk,
            )
            if reasons:
                raise forms.ValidationError(reasons)
        return data

    def save_members(self, council):
        R = CouncilMember.Role  # noqa: N806
        d = self.cleaned_data
        wanted = [(d["chair"], R.CHAIR), (d["secretary"], R.SECRETARY), (d["reviewer"], R.REVIEWER)]
        wanted += [(lec, R.MEMBER) for lec in d.get("others") or []]
        keep = []
        for lec, role in wanted:
            m, _ = CouncilMember.objects.update_or_create(council=council, lecturer=lec, defaults={"role": role})
            keep.append(m.pk)
        council.members.exclude(pk__in=keep).delete()  # bỏ thành viên cũ (kèm điểm họ đã chấm — chưa chốt)


class GradeRowForm(forms.Form):
    score = forms.DecimalField(label="Điểm", min_value=0, max_value=10, decimal_places=1, required=False)
    comment = forms.CharField(label="Nhận xét", required=False, max_length=2000)


class ProgressForm(AtlasForm, forms.ModelForm):
    class Meta:
        model = ProgressReport
        fields = ["milestone", "percent", "done", "next_plan", "issues", "file"]
        widgets = {
            "done": forms.Textarea(attrs={"rows": 4}),
            "next_plan": forms.Textarea(attrs={"rows": 3}),
            "issues": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, period, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["milestone"].queryset = Milestone.objects.filter(period=period)
        self.fields["milestone"].empty_label = "Cập nhật thường (không theo mốc)"
        self.fields["milestone"].label_from_instance = lambda m: f"{m.title} (hạn {m.due_at:%d/%m/%Y})"
        self.fields["percent"].widget.attrs.update(min=0, max=100, step=5)
        self.fields["file"].widget.attrs["accept"] = ".pdf,.docx,.zip"

    def clean_file(self):
        return _check_file(self.cleaned_data.get("file"), ["pdf", "docx", "zip"], 30)


class MilestoneForm(AtlasForm, forms.ModelForm):
    FMT = "%Y-%m-%dT%H:%M"

    class Meta:
        model = Milestone
        fields = ["title", "due_at", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["due_at"].widget = forms.DateTimeInput(
            attrs={"type": "datetime-local", "class": "form-control"}, format=self.FMT
        )
        self.fields["due_at"].input_formats = [self.FMT]
