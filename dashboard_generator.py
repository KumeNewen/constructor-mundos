import json
from pathlib import Path
from datetime import datetime

METRICS_DIR = Path(__file__).resolve().parent / "metrics"
HISTORY_FILE = METRICS_DIR / "history.json"
DASHBOARD_FILE = METRICS_DIR / "dashboard.html"


def load_history():
    if HISTORY_FILE.exists():
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"runs": []}


def generate_dashboard():
    history = load_history()
    runs = history.get("runs", [])

    if not runs:
        html = """
        <!DOCTYPE html>
        <html>
        <head><meta charset="UTF-8"><title>Dashboard Kume</title></head>
        <body>
            <h1>📊 Dashboard de Métricas</h1>
            <p>No hay ejecuciones registradas aún. Ejecuta el pipeline para empezar.</p>
        </body>
        </html>
        """
        with open(DASHBOARD_FILE, "w", encoding="utf-8") as f:
            f.write(html)
        return

    # Preparar datos para gráficos
    fechas = []
    productos = []
    packs = []
    imagenes = []
    errores = []

    for r in runs[-20:]:  # Últimas 20 ejecuciones
        fechas.append(r.get("fecha", "N/A")[:16])
        productos.append(r.get("productos_procesados", 0))
        packs.append(r.get("packs_generados", 0))
        imagenes.append(r.get("imagenes_subidas", 0))
        errores.append(r.get("errores", 0))

    # Resumen
    total_productos = sum(productos)
    total_packs = sum(packs)
    total_imagenes = sum(imagenes)
    total_errores = sum(errores)
    ultima = runs[-1].get("fecha", "N/A")

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>📊 Dashboard Kume Newen</title>
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <style>
            body {{
                font-family: Arial, sans-serif;
                background: #f4f6f9;
                padding: 20px;
                margin: 0;
            }}
            .container {{ max-width: 1200px; margin: auto; }}
            h1 {{ color: #1a2b3c; border-bottom: 3px solid #2ecc71; padding-bottom: 10px; }}
            .cards {{
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                gap: 20px;
                margin: 20px 0;
            }}
            .card {{
                background: white;
                border-radius: 12px;
                padding: 20px;
                box-shadow: 0 2px 8px rgba(0,0,0,0.1);
                text-align: center;
            }}
            .card h3 {{ margin: 0; color: #666; font-size: 14px; }}
            .card .value {{ font-size: 28px; font-weight: bold; margin: 10px 0 0; }}
            .card .value.green {{ color: #2ecc71; }}
            .card .value.blue {{ color: #3498db; }}
            .card .value.orange {{ color: #f39c12; }}
            .card .value.red {{ color: #e74c3c; }}
            .card .value.purple {{ color: #9b59b6; }}
            .chart-container {{
                background: white;
                border-radius: 12px;
                padding: 20px;
                margin: 20px 0;
                box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            }}
            .footer {{ margin-top: 30px; font-size: 12px; color: #999; text-align: center; }}
            .badge {{
                background: #2ecc71;
                color: white;
                padding: 2px 10px;
                border-radius: 20px;
                font-size: 12px;
                margin-left: 10px;
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>📊 Dashboard Kume Newen <span class="badge">v1.0</span></h1>
            <p>Última ejecución: <strong>{ultima}</strong></p>

            <div class="cards">
                <div class="card">
                    <h3>📦 Productos Procesados</h3>
                    <div class="value green">{total_productos}</div>
                </div>
                <div class="card">
                    <h3>📦 Packs Generados</h3>
                    <div class="value blue">{total_packs}</div>
                </div>
                <div class="card">
                    <h3>🖼️ Imágenes Subidas</h3>
                    <div class="value purple">{total_imagenes}</div>
                </div>
                <div class="card">
                    <h3>❌ Errores</h3>
                    <div class="value red">{total_errores}</div>
                </div>
                <div class="card">
                    <h3>🔄 Ejecuciones</h3>
                    <div class="value orange">{len(runs)}</div>
                </div>
            </div>

            <div class="chart-container">
                <h3>📈 Evolución (últimas 20 ejecuciones)</h3>
                <canvas id="metricsChart" width="800" height="300"></canvas>
            </div>

            <div class="footer">
                Dashboard generado automáticamente el {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
            </div>
        </div>

        <script>
            const ctx = document.getElementById('metricsChart').getContext('2d');
            new Chart(ctx, {{
                type: 'line',
                data: {{
                    labels: {fechas},
                    datasets: [
                        {{
                            label: 'Productos',
                            data: {productos},
                            borderColor: '#2ecc71',
                            backgroundColor: 'rgba(46, 204, 113, 0.1)',
                            fill: true,
                            tension: 0.3
                        }},
                        {{
                            label: 'Packs',
                            data: {packs},
                            borderColor: '#3498db',
                            backgroundColor: 'rgba(52, 152, 219, 0.1)',
                            fill: true,
                            tension: 0.3
                        }},
                        {{
                            label: 'Imágenes',
                            data: {imagenes},
                            borderColor: '#9b59b6',
                            backgroundColor: 'rgba(155, 89, 182, 0.1)',
                            fill: true,
                            tension: 0.3
                        }},
                        {{
                            label: 'Errores',
                            data: {errores},
                            borderColor: '#e74c3c',
                            backgroundColor: 'rgba(231, 76, 60, 0.1)',
                            fill: true,
                            tension: 0.3
                        }}
                    ]
                }},
                options: {{
                    responsive: true,
                    plugins: {{
                        legend: {{ position: 'top' }}
                    }},
                    scales: {{
                        y: {{ beginAtZero: true }}
                    }}
                }}
            }});
        </script>
    </body>
    </html>
    """

    with open(DASHBOARD_FILE, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"✅ Dashboard generado en: {DASHBOARD_FILE}")


if __name__ == "__main__":
    generate_dashboard()