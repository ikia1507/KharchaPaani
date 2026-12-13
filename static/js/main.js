(function () {
    "use strict";

    var themeToggle = document.getElementById("themeToggle");
    if (themeToggle) {
        themeToggle.addEventListener("click", function () {
            var isDark = document.documentElement.dataset.theme === "dark";
            if (isDark) {
                delete document.documentElement.dataset.theme;
                localStorage.setItem("kharchapaani-theme", "light");
            } else {
                document.documentElement.dataset.theme = "dark";
                localStorage.setItem("kharchapaani-theme", "dark");
            }
        });
    }

    function readJson(id) {
        var element = document.getElementById(id);
        return element ? JSON.parse(element.textContent) : [];
    }

    function drawCategoryChart() {
        var canvas = document.getElementById("categoryChart");
        if (!canvas) return;
        var data = readJson("categoryData");
        var context = canvas.getContext("2d");
        var size = canvas.width = canvas.offsetWidth * 2;
        canvas.height = 440;
        if (!data.length) {
            context.fillStyle = getComputedStyle(document.documentElement).getPropertyValue("--ink-muted");
            context.font = "28px sans-serif";
            context.fillText("No spending this month", 30, 220);
            return;
        }
        var cx = size * 0.42;
        var cy = 220;
        var radius = 130;
        var total = data.reduce(function (sum, item) { return sum + item.total; }, 0);
        var start = -Math.PI / 2;
        data.forEach(function (item) {
            var end = start + (item.total / total) * Math.PI * 2;
            context.beginPath();
            context.moveTo(cx, cy);
            context.arc(cx, cy, radius, start, end);
            context.closePath();
            context.fillStyle = item.color || "#1a472a";
            context.fill();
            start = end;
        });
        context.fillStyle = getComputedStyle(document.documentElement).getPropertyValue("--paper-card");
        context.beginPath();
        context.arc(cx, cy, 72, 0, Math.PI * 2);
        context.fill();
        data.forEach(function (item, index) {
            var y = 72 + index * 48;
            context.fillStyle = item.color || "#1a472a";
            context.fillRect(size * 0.72, y - 12, 24, 24);
            context.fillStyle = getComputedStyle(document.documentElement).getPropertyValue("--ink");
            context.font = "24px sans-serif";
            context.fillText(item.name + "  ₹" + (item.total / 100).toFixed(0), size * 0.72 + 36, y + 7);
        });
    }

    function drawMonthChart() {
        var canvas = document.getElementById("monthChart");
        if (!canvas) return;
        var data = readJson("monthData").slice().reverse();
        var context = canvas.getContext("2d");
        var width = canvas.width = canvas.offsetWidth * 2;
        canvas.height = 440;
        if (!data.length) return;
        var max = Math.max.apply(null, data.map(function (item) { return item.total; }));
        var chartWidth = width - 80;
        var barWidth = chartWidth / data.length * 0.55;
        var gap = chartWidth / data.length;
        context.textAlign = "center";
        context.font = "22px sans-serif";
        data.forEach(function (item, index) {
            var x = 40 + gap * index + (gap - barWidth) / 2;
            var height = (item.total / max) * 300;
            var y = 360 - height;
            context.fillStyle = "#1a472a";
            context.fillRect(x, y, barWidth, height);
            context.fillStyle = getComputedStyle(document.documentElement).getPropertyValue("--ink");
            context.fillText(item.month.slice(5), x + barWidth / 2, 400);
            context.fillText("₹" + Math.round(item.total / 100), x + barWidth / 2, y - 12);
        });
    }

    if (document.getElementById("categoryChart")) {
        drawCategoryChart();
        drawMonthChart();
        window.addEventListener("resize", function () {
            drawCategoryChart();
            drawMonthChart();
        });
    }

    var quickAddOverlay = document.getElementById("quickAddOverlay");
    var openQuickAdd = document.getElementById("openQuickAdd");
    var closeQuickAdd = document.getElementById("closeQuickAdd");
    var quickAddForm = document.getElementById("quickAddForm");
    if (openQuickAdd && quickAddOverlay) {
        openQuickAdd.addEventListener("click", function () {
            var dateInput = quickAddForm.querySelector("[name='expense_date']");
            if (!dateInput.value) dateInput.value = new Date().toISOString().slice(0, 10);
            quickAddOverlay.hidden = false;
            quickAddForm.querySelector("[name='amount']").focus();
        });
        closeQuickAdd.addEventListener("click", function () { quickAddOverlay.hidden = true; });
        quickAddOverlay.addEventListener("click", function (event) {
            if (event.target === quickAddOverlay) quickAddOverlay.hidden = true;
        });
        quickAddForm.addEventListener("submit", function (event) {
            event.preventDefault();
            var payload = Object.fromEntries(new FormData(quickAddForm));
            fetch("/expenses/add", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRF-Token": document.querySelector("meta[name='csrf-token']").content
                },
                body: JSON.stringify(payload)
            }).then(function (response) {
                if (!response.ok) return response.json().then(function (body) { throw new Error(body.error); });
                return response.json();
            }).then(function () {
                window.location.reload();
            }).catch(function (error) {
                document.getElementById("quickAddError").textContent = error.message;
            });
        });
    }

    document.querySelectorAll(".expense-row").forEach(function (row) {
        row.addEventListener("dblclick", function () {
            var editLink = row.querySelector(".row-actions a");
            if (editLink) window.location.href = editLink.href;
        });
    });

    var searchInput = document.querySelector("input[name='search']");
    if (searchInput) {
        var timer;
        searchInput.addEventListener("input", function () {
            clearTimeout(timer);
            timer = setTimeout(function () {
                var form = searchInput.closest("form");
                var params = new URLSearchParams(new FormData(form));
                window.history.replaceState({}, "", "?" + params.toString());
            }, 400);
        });
    }

    document.addEventListener("keydown", function (event) {
        if (event.key.toLowerCase() === "n" && !/INPUT|TEXTAREA|SELECT/.test(event.target.tagName)) {
            if (openQuickAdd) openQuickAdd.click();
        }
        if (event.key === "/" && searchInput && !/INPUT|TEXTAREA|SELECT/.test(event.target.tagName)) {
            event.preventDefault();
            searchInput.focus();
        }
    });
})();
