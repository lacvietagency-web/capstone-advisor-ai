// Bật / tắt thông báo đẩy trên thiết bị này (trang Cài đặt). iPhone: chỉ chạy khi mở từ biểu tượng app (iOS 16.4+).
(() => {
  const box = document.querySelector("[data-push]");
  if (!box) return;
  const $ = (s) => box.querySelector(s);
  const status = $("[data-push-status]"), on = $("[data-push-on]"), off = $("[data-push-off]"), test = $("[data-push-test]");
  const csrf = (document.cookie.match(/csrftoken=([^;]+)/) || [])[1] || "";
  const post = (url, body) =>
    fetch(url, { method: "POST", headers: { "X-CSRFToken": csrf, "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  const key = Uint8Array.from(atob(box.dataset.key.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
  const show = (text, state) => {
    status.textContent = text;
    on.hidden = state !== "off";
    off.hidden = test.hidden = state !== "on";
  };
  const ios = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const standalone = navigator.standalone || matchMedia("(display-mode: standalone)").matches;
  if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) {
    show(ios && !standalone
      ? "Trên iPhone: cài app vào màn hình chính (Safari → Chia sẻ → Thêm vào MH chính), mở app từ biểu tượng rồi vào lại Cài đặt để bật. Cần iOS 16.4 trở lên."
      : "Trình duyệt này chưa hỗ trợ thông báo đẩy.", "none");
    return;
  }
  // service worker chưa sẵn sàng sau 4 giây (trình duyệt chặn, chế độ riêng tư) → báo, không treo "Đang kiểm tra…"
  const ready = () => Promise.race([navigator.serviceWorker.ready,
    new Promise((_, no) => setTimeout(() => no(new Error("sw")), 4000))]);
  const refresh = async () => {
    let sub;
    try {
      sub = await (await ready()).pushManager.getSubscription();
    } catch (_) { // Firefox riêng tư / tắt dịch vụ đẩy: không lấy được trạng thái
      show("Trình duyệt này đang tắt dịch vụ thông báo (chế độ riêng tư hoặc bị chặn). Mở bằng cửa sổ thường hoặc trình duyệt khác.", "none");
      return;
    }
    if (Notification.permission === "denied") show("Bạn đã chặn thông báo. Mở Cài đặt của máy → Thông báo → Đồ Án LV để cho phép lại.", "none");
    else if (sub) { await post(box.dataset.bat, sub.toJSON()); show("Máy này đang nhận thông báo: GV duyệt, nhắc hạn mốc, lịch bảo vệ, kết quả.", "on"); }
    else show("Máy này chưa nhận thông báo. Bấm Bật để nhận ngay khi có việc mới, không cần mở email.", "off");
  };
  on.addEventListener("click", async () => {
    const perm = await Notification.requestPermission(); // gọi ngay trong lượt bấm: iPhone bắt buộc
    if (perm !== "granted") return refresh();
    try {
      const reg = await ready();
      const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key });
      const r = await post(box.dataset.bat, sub.toJSON());
      if (!r.ok) throw new Error(r.status);
    } catch (e) {
      show("Chưa bật được (" + e.message + "). Thử lại sau ít phút.", "off");
      return;
    }
    refresh();
  });
  off.addEventListener("click", async () => {
    try {
      const sub = await (await ready()).pushManager.getSubscription();
      if (sub) { await post(box.dataset.tat, { endpoint: sub.endpoint }); await sub.unsubscribe(); }
    } finally { refresh(); }
  });
  test.addEventListener("click", async () => {
    const r = await (await post(box.dataset.thu)).json();
    status.textContent = r.sent ? "Đã gửi thử. Thông báo sẽ hiện sau vài giây." : "Gửi thử không được. Bấm Tắt rồi Bật lại.";
  });
  refresh();
})();
