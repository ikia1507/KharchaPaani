(function () {
    "use strict";

    function cssVariable(name) {
        return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    }

    function formatRupees(paise) {
        return "₹" + new Intl.NumberFormat("en-IN", {
            maximumFractionDigits: 0
        }).format(paise / 100);
    }

    function prepareCanvas(canvas, height) {
        var width = canvas.clientWidth;
        var ratio = window.devicePixelRatio || 1;
        canvas.style.height = height + "px";
        canvas.width = Math.round(width * ratio);
        canvas.height = Math.round(height * ratio);
        var context = canvas.getContext("2d");
        context.setTransform(ratio, 0, 0, ratio, 0, 0);
        return { context: context, width: width, height: height };
    }

    function readJson(id) {
        var element = document.getElementById(id);
        return element ? JSON.parse(element.textContent) : [];
    }

    function drawCategoryChart() {
        var canvas = document.getElementById("categoryChart");
        if (!canvas) return;
        var width = canvas.clientWidth;
        var narrow = width < 420;
        var chart = prepareCanvas(canvas, narrow ? 390 : 250);
        var context = chart.context;
        width = chart.width;
        var height = chart.height;
        var data = readJson("categoryData");
        var ink = cssVariable("--ink");
        var muted = cssVariable("--ink-muted");
        var card = cssVariable("--paper-card");

        context.clearRect(0, 0, width, height);
        context.font = "13px sans-serif";
        context.textAlign = "left";
        context.textBaseline = "middle";

        if (!data.length) {
            context.fillStyle = muted;
            context.fillText("No spending recorded yet", 16, height / 2);
            return;
        }

        var total = data.reduce(function (sum, item) { return sum + item.total; }, 0);
        var centerX = narrow ? width / 2 : width * 0.28;
        var centerY = narrow ? 66 : height / 2;
        var radius = narrow
            ? Math.min(54, width * 0.24)
            : Math.min(82, height * 0.36, width * 0.2);
        var start = -Math.PI / 2;
        data.forEach(function (item) {
            var end = start + (item.total / total) * Math.PI * 2;
            context.beginPath();
            context.moveTo(centerX, centerY);
            context.arc(centerX, centerY, radius, start, end);
            context.closePath();
            context.fillStyle = item.color || cssVariable("--chart-bar");
            context.fill();
            start = end;
        });

        context.beginPath();
        context.arc(centerX, centerY, radius * 0.53, 0, Math.PI * 2);
        context.fillStyle = card;
        context.fill();
        context.fillStyle = ink;
        context.textAlign = "center";
        context.font = "600 12px sans-serif";
        context.fillText("Total", centerX, centerY - 8);
        context.font = "600 14px sans-serif";
        context.fillText(formatRupees(total), centerX, centerY + 11);

        var legendX = narrow ? 20 : width * 0.54;
        var legendY = narrow ? 147 : Math.max(20, (height - data.length * 27) / 2);
        data.forEach(function (item, index) {
            var y = legendY + index * 27;
            context.fillStyle = item.color || cssVariable("--chart-bar");
            context.fillRect(legendX, y - 7, 14, 14);
            context.fillStyle = ink;
            context.textAlign = "left";
            context.font = "13px sans-serif";
            context.fillText(
                item.name + "  " + formatRupees(item.total),
                legendX + 22,
                y,
                Math.max(20, width - legendX - 28)
            );
        });
    }

    function drawMonthChart() {
        var canvas = document.getElementById("monthChart");
        if (!canvas) return;
        var chart = prepareCanvas(canvas, 250);
        var context = chart.context;
        var width = chart.width;
        var height = chart.height;
        var data = readJson("monthData");
        var ink = cssVariable("--ink");
        var muted = cssVariable("--ink-muted");
        var grid = cssVariable("--chart-grid");
        var barColor = cssVariable("--chart-bar");
        context.clearRect(0, 0, width, height);

        if (!data.length) {
            context.fillStyle = muted;
            context.font = "13px sans-serif";
            context.fillText("No spending recorded yet", 16, height / 2);
            return;
        }

        var left = 54;
        var right = 12;
        var top = 18;
        var bottom = 42;
        var plotWidth = width - left - right;
        var plotHeight = height - top - bottom;
        var max = Math.max.apply(null, data.map(function (item) { return item.total; }));
        max = max > 0 ? max : 100;
        context.font = "11px sans-serif";
        context.textAlign = "right";
        context.textBaseline = "middle";

        [0, 0.5, 1].forEach(function (step) {
            var y = top + plotHeight * (1 - step);
            context.beginPath();
            context.moveTo(left, y);
            context.lineTo(width - right, y);
            context.strokeStyle = grid;
            context.lineWidth = 1;
            context.stroke();
            context.fillStyle = muted;
            context.fillText(formatRupees(max * step), left - 8, y);
        });

        var bandWidth = plotWidth / data.length;
        var barWidth = Math.min(42, bandWidth * 0.55);
        data.forEach(function (item, index) {
            var x = left + bandWidth * index + (bandWidth - barWidth) / 2;
            var barHeight = item.total ? Math.max(2, (item.total / max) * plotHeight) : 0;
            var y = top + plotHeight - barHeight;
            if (barHeight) {
                context.fillStyle = barColor;
                context.fillRect(x, y, barWidth, barHeight);
                if (width >= 380) {
                    context.fillStyle = ink;
                    context.textAlign = "center";
                    context.textBaseline = "bottom";
                    context.font = "11px sans-serif";
                    context.fillText(formatRupees(item.total), x + barWidth / 2, y - 4);
                }
            }
            var month = new Date(item.month + "-01T00:00:00");
            var label = new Intl.DateTimeFormat("en-IN", bandWidth >= 46
                ? { month: "short", year: "2-digit" }
                : { month: "short" }).format(month);
            var middleIndex = Math.floor((data.length - 1) / 2);
            if (width < 380 && index !== 0 && index !== middleIndex && index !== data.length - 1) {
                return;
            }
            context.fillStyle = muted;
            context.textAlign = "center";
            context.textBaseline = "top";
            context.font = "11px sans-serif";
            context.fillText(label, x + barWidth / 2, top + plotHeight + 10);
        });
    }

    function drawCharts() {
        drawCategoryChart();
        drawMonthChart();
    }

    var themeToggle = document.getElementById("themeToggle");
    if (themeToggle) {
        function updateThemeToggle() {
            var isDark = document.documentElement.dataset.theme === "dark";
            themeToggle.textContent = isDark ? "☀" : "◐";
            themeToggle.setAttribute(
                "aria-label",
                isDark ? "Switch to light theme" : "Switch to dark theme"
            );
            themeToggle.setAttribute("title", isDark ? "Light theme" : "Dark theme");
        }
        updateThemeToggle();
        themeToggle.addEventListener("click", function () {
            var isDark = document.documentElement.dataset.theme === "dark";
            if (isDark) {
                delete document.documentElement.dataset.theme;
                localStorage.setItem("kharchapaani-theme", "light");
            } else {
                document.documentElement.dataset.theme = "dark";
                localStorage.setItem("kharchapaani-theme", "dark");
            }
            updateThemeToggle();
            drawCharts();
        });
    }

    if (document.getElementById("categoryChart")) {
        drawCharts();
        window.addEventListener("resize", drawCharts);
    }

    var quickAddOverlay = document.getElementById("quickAddOverlay");
    var openQuickAdd = document.getElementById("openQuickAdd");
    var openAddExpense = document.getElementById("openAddExpense");
    var closeQuickAdd = document.getElementById("closeQuickAdd");
    var quickAddForm = document.getElementById("quickAddForm");
    if (openQuickAdd && quickAddOverlay) {
        function openAddDialog() {
            var dateInput = quickAddForm.querySelector("[name='expense_date']");
            if (!dateInput.value) dateInput.value = new Date().toISOString().slice(0, 10);
            quickAddOverlay.hidden = false;
            quickAddForm.querySelector("[name='amount']").focus();
        }
        openQuickAdd.addEventListener("click", openAddDialog);
        if (openAddExpense) openAddExpense.addEventListener("click", openAddDialog);
        closeQuickAdd.addEventListener("click", function () {
            quickAddOverlay.hidden = true;
        });
        quickAddOverlay.addEventListener("click", function (event) {
            if (event.target === quickAddOverlay) quickAddOverlay.hidden = true;
        });
        quickAddForm.addEventListener("submit", function (event) {
            event.preventDefault();
            var submitButton = quickAddForm.querySelector("[type='submit']");
            var errorElement = document.getElementById("quickAddError");
            var payload = Object.fromEntries(new FormData(quickAddForm));
            submitButton.disabled = true;
            errorElement.textContent = "";

            fetch(quickAddForm.action, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "X-CSRF-Token": document.querySelector("meta[name='csrf-token']").content
                },
                body: JSON.stringify(payload)
            }).then(function (response) {
                var contentType = response.headers.get("content-type") || "";
                if (!contentType.includes("application/json")) {
                    throw new Error(
                        response.status === 401
                            ? "Your session expired. Sign in again."
                            : "The server returned an unexpected response. Refresh the page and try again."
                    );
                }
                return response.json().then(function (body) {
                    if (!response.ok) {
                        throw new Error(body.error || "Could not save this expense.");
                    }
                    return body;
                });
            }).then(function () {
                window.location.reload();
            }).catch(function (error) {
                errorElement.textContent = error.message || "Could not save this expense.";
                submitButton.disabled = false;
            });
        });
    }

    var editOverlay = document.getElementById("editExpenseOverlay");
    var editForm = document.getElementById("editExpenseForm");
    var editError = document.getElementById("editExpenseError");
    var deleteOverlay = document.getElementById("deleteExpenseOverlay");
    var deleteForm = document.getElementById("deleteExpenseForm");
    var deleteError = document.getElementById("deleteExpenseError");
    var csrfToken = document.querySelector("meta[name='csrf-token']").content;

    function closeDialog(overlay) {
        if (overlay) overlay.hidden = true;
    }

    function jsonRequest(url, payload) {
        return fetch(url, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Accept": "application/json",
                "X-CSRF-Token": csrfToken
            },
            body: payload ? JSON.stringify(payload) : null
        }).then(function (response) {
            return response.json().then(function (body) {
                if (!response.ok) throw new Error(body.error || "Request failed.");
                return body;
            });
        });
    }

    document.querySelectorAll(".edit-expense").forEach(function (button) {
        button.addEventListener("click", function () {
            editForm.action = button.dataset.url;
            editForm.elements.amount.value = button.dataset.amount;
            editForm.elements.category_id.value = button.dataset.categoryId;
            editForm.elements.payment_method.value = button.dataset.paymentMethod;
            editForm.elements.expense_date.value = button.dataset.expenseDate;
            editForm.elements.description.value = button.dataset.description;
            editError.textContent = "";
            editOverlay.hidden = false;
            editForm.elements.amount.focus();
        });
    });

    if (editForm) {
        editForm.addEventListener("submit", function (event) {
            event.preventDefault();
            var submitButton = editForm.querySelector("[type='submit']");
            submitButton.disabled = true;
            editError.textContent = "";
            jsonRequest(editForm.action, Object.fromEntries(new FormData(editForm)))
                .then(function () { window.location.reload(); })
                .catch(function (error) {
                    editError.textContent = error.message;
                    submitButton.disabled = false;
                });
        });
    }

    document.querySelectorAll(".delete-expense").forEach(function (button) {
        button.addEventListener("click", function () {
            deleteForm.action = button.dataset.url;
            document.getElementById("deleteExpenseSummary").textContent =
                button.dataset.categoryName + " · ₹" + button.dataset.amount +
                " · " + button.dataset.expenseDate;
            document.getElementById("deleteExpenseDescription").textContent =
                button.dataset.description;
            deleteError.textContent = "";
            deleteOverlay.hidden = false;
        });
    });

    if (deleteForm) {
        deleteForm.addEventListener("submit", function (event) {
            event.preventDefault();
            var submitButton = deleteForm.querySelector("[type='submit']");
            submitButton.disabled = true;
            deleteError.textContent = "";
            jsonRequest(deleteForm.action, {})
                .then(function () { window.location.reload(); })
                .catch(function (error) {
                    deleteError.textContent = error.message;
                    submitButton.disabled = false;
                });
        });
    }

    ["closeEditExpense", "cancelEditExpense"].forEach(function (id) {
        var control = document.getElementById(id);
        if (control) control.addEventListener("click", function () { closeDialog(editOverlay); });
    });
    ["closeDeleteExpense", "cancelDeleteExpense"].forEach(function (id) {
        var control = document.getElementById(id);
        if (control) control.addEventListener("click", function () { closeDialog(deleteOverlay); });
    });
    [quickAddOverlay, editOverlay, deleteOverlay].forEach(function (overlay) {
        if (!overlay) return;
        overlay.addEventListener("click", function (event) {
            if (event.target === overlay) closeDialog(overlay);
        });
    });

    document.querySelectorAll(".expense-row").forEach(function (row) {
        row.addEventListener("dblclick", function () {
            var editButton = row.querySelector(".edit-expense");
            if (editButton) editButton.click();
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
        if (event.key === "Escape") {
            [quickAddOverlay, editOverlay, deleteOverlay].forEach(function (overlay) {
                if (overlay) overlay.hidden = true;
            });
        }
        if (event.key.toLowerCase() === "n" && !/INPUT|TEXTAREA|SELECT/.test(event.target.tagName)) {
            if (openQuickAdd) openQuickAdd.click();
        }
        if (event.key === "/" && searchInput && !/INPUT|TEXTAREA|SELECT/.test(event.target.tagName)) {
            event.preventDefault();
            searchInput.focus();
        }
    });
})();
