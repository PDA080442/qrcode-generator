const box = document.querySelector("[name=consent]");
if (box) {
  box.addEventListener("change", () => {
    if (!box.checked || !navigator.geolocation) {
      return;
    }
    navigator.geolocation.getCurrentPosition((position) => {
      const lat = document.querySelector("[name=lat]");
      const lng = document.querySelector("[name=lng]");
      if (lat) lat.value = String(position.coords.latitude);
      if (lng) lng.value = String(position.coords.longitude);
    });
  });
}
