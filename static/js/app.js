function addRubricRow() {
    const container = document.getElementById("rubric-rows");
    if (!container) return;
    const row = document.createElement("div");
    row.className = "row g-2 mb-2";
    row.innerHTML = `
        <div class="col-md-7">
            <input type="text" name="rubric_title[]" class="form-control" placeholder="Criterion title">
        </div>
        <div class="col-md-3">
            <input type="number" step="0.5" name="rubric_max[]" class="form-control" placeholder="Max">
        </div>
        <div class="col-md-2">
            <button type="button" class="btn btn-outline-danger w-100" onclick="this.parentElement.parentElement.remove()">Remove</button>
        </div>
    `;
    container.appendChild(row);
}

async function renderAdminCharts() {
    const canvas = document.getElementById("portalStatsChart");
    if (!canvas || typeof Chart === "undefined") return;

    const res = await fetch("/api/stats");
    if (!res.ok) return;
    const data = await res.json();

    new Chart(canvas, {
        type: "bar",
        data: {
            labels: ["Courses", "Examinations", "Bookings", "Evaluated", "Pending Evals"],
            datasets: [{
                label: "Portal Metrics",
                data: [
                    data.courses,
                    data.examinations,
                    data.bookings,
                    data.evaluated,
                    data.pending_evaluations
                ],
                backgroundColor: ["#0d6efd", "#6610f2", "#198754", "#0dcaf0", "#ffc107"]
            }]
        },
        options: {
            responsive: true,
            plugins: { legend: { display: false } }
        }
    });
}

document.addEventListener("DOMContentLoaded", renderAdminCharts);