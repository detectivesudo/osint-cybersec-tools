document.addEventListener("DOMContentLoaded", function () {
    var clockEl = document.getElementById("live-clock");

    function updateClock() {
        var now = new Date();
        var hours = now.getHours();
        var minutes = now.getMinutes();
        var ampm = hours >= 12 ? "PM" : "AM";
        hours = hours % 12 || 12;
        var timeStr = hours + ":" + String(minutes).padStart(2, "0") + " " + ampm;
        if (clockEl) {
            clockEl.textContent = timeStr;
        }
    }

    updateClock();
    setInterval(updateClock, 30000);

    // Auto-refresh every 30 minutes
    setInterval(function () {
        window.location.reload();
    }, 30 * 60 * 1000);

    // Smooth scroll for anchor links
    document.querySelectorAll('a[href^="#"]').forEach(function (anchor) {
        anchor.addEventListener("click", function (e) {
            e.preventDefault();
            var target = document.querySelector(this.getAttribute("href"));
            if (target) {
                target.scrollIntoView({ behavior: "smooth" });
            }
        });
    });
});
