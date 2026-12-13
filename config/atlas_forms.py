"""Gắn class Bootstrap của giao diện ATLAS cho mọi ô nhập, để form mới không phải khai báo widget từng ô."""

from django import forms


class AtlasForm:
    """Mixin đặt trước forms.Form / ModelForm: ô chọn → form-select, ô đánh dấu giữ nguyên, còn lại form-control."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            w = f.widget
            if isinstance(w, forms.CheckboxInput | forms.CheckboxSelectMultiple | forms.RadioSelect):
                continue
            w.attrs.setdefault("class", "form-select" if isinstance(w, forms.Select) else "form-control")
