from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse
import math

app = FastAPI(title="ElectroCalc Pro")

# ====================== ТАБЛИЦЫ ======================
TABLES = {
    "pue": {1.5: 19, 2.5: 27, 4: 38, 6: 46, 10: 70, 16: 85, 25: 115, 35: 135, 50: 175, 70: 215, 95: 260},
    "iec": {1.5: 23, 2.5: 31, 4: 42, 6: 54, 10: 73, 16: 95, 25: 125, 35: 151, 50: 182},
    "nec": {1.5: 20, 2.5: 27, 4: 36, 6: 48, 10: 66, 16: 88, 25: 115, 35: 145, 50: 175}
}

BREAKERS = [6, 10, 16, 20, 25, 32, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400]

LAYING_FACTORS = {
    "На воздухе": 1.0,
    "В трубе": 0.82,
    "В земле": 1.15
}

# ====================== ФУНКЦИИ ======================
def calculate_current(power_kw: float, voltage: int = 220, phases: int = 1) -> float:
    cos_phi = 0.95
    if phases == 1:
        return (power_kw * 1000) / (voltage * cos_phi)
    return (power_kw * 1000) / (math.sqrt(3) * voltage * cos_phi)

def select_breaker(current: float, standard: str) -> str:
    multiplier = 1.25 if standard == "nec" else 1.15
    for b in BREAKERS:
        if b >= current * multiplier:
            return str(b)
    return "Очень большая нагрузка"

def recommend_section(current: float, standard: str, material: str = "Cu", laying: str = "На воздухе") -> str:
    factor = LAYING_FACTORS.get(laying, 1.0)
    adjusted_current = current / factor
    table = TABLES.get(standard, TABLES["pue"])
    for sec, max_i in sorted(table.items()):
        if max_i >= adjusted_current:
            return str(sec)
    return "Требуется специалист"

def calculate_voltage_drop(current: float, length: float, section: float, voltage: int = 220, phases: int = 1, material: str = "Cu"):
    rho = 0.018 if material == "Cu" else 0.029
    if phases == 1:
        drop_v = (2 * current * rho * length) / section
    else:
        drop_v = (math.sqrt(3) * current * rho * length) / section
    percent = (drop_v / voltage) * 100
    return round(drop_v, 2), round(percent, 2)

def recommend_protection(current: float, load_type: str, is_wet: bool = False, is_critical: bool = False, is_motor: bool = False):
    rec = {}
    load = load_type.lower()
    if is_critical or any(x in load for x in ["бассейн", "сауна", "баня", "фонтан"]):
        rec["УЗО"] = "10 мА, тип A — обязательно"
    elif is_wet or any(x in load for x in ["ванная", "душ", "наружн", "гараж", "улица"]):
        rec["УЗО"] = "10–30 мА, тип A"
    elif any(x in load for x in ["плита", "духовка", "варочная"]):
        rec["УЗО"] = "30 мА, тип A"
    elif "освещение" in load:
        rec["УЗО"] = "30 мА, тип AC или A"
    elif any(x in load for x in ["стиральн", "бойлер", "водонагрев"]):
        rec["УЗО"] = "10–30 мА, тип A"
    else:
        rec["УЗО"] = "30 мА, тип A"

    rec["Дифавтомат"] = f"{rec['УЗО']}, номинал {int(current*1.25)} А"
    rec["Реле напряжения"] = "Обязательно на вводе (УЗМ, Zubr, РН-260)"
    if is_motor:
        rec["⚠️ Пусковой ток"] = "5–7 × номинальный. Рекомендуется автомат характеристики D"
    return rec

# ====================== HTML ======================
HTML_CONTENT = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ElectroCalc Pro — Калькулятор электрики</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://unpkg.com/htmx.org@2.0.4/dist/htmx.min.js"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.6.0/css/all.min.css">
    <style>
        body { background: linear-gradient(135deg, #0a0f1c 0%, #1a2338 100%); }
        .glass { background: rgba(15, 23, 42, 0.85); backdrop-filter: blur(20px); border: 1px solid rgba(148, 163, 184, 0.15); }
        .result-card:hover { transform: translateY(-5px); }
    </style>
</head>
<body class="text-slate-200 min-h-screen">
    <nav class="bg-slate-950 border-b border-slate-700 sticky top-0 z-50">
        <div class="max-w-7xl mx-auto px-8 py-6 flex justify-between items-center">
            <h1 class="text-4xl font-bold flex items-center gap-3">⚡ ElectroCalc <span class="text-blue-400">Pro</span></h1>
        </div>
    </nav>

    <div class="max-w-7xl mx-auto px-8 py-10">
        <div class="flex justify-center gap-12 mb-12 border-b border-slate-700">
            <button onclick="showTab(1)" id="btn1" class="tab-btn active text-2xl font-semibold pb-4 border-b-4 border-blue-500">Калькулятор</button>
            <button onclick="showTab(2)" id="btn2" class="tab-btn text-2xl font-semibold pb-4">Защита и УЗО</button>
        </div>

        <!-- TAB 1 -->
        <div id="tab1" class="tab-content">
            <div class="glass rounded-3xl p-12 max-w-5xl mx-auto">
                <form hx-post="/calculate/" hx-target="#result1" class="grid grid-cols-1 md:grid-cols-3 gap-8">
                    <div>
                        <label class="block text-slate-400 mb-2">Стандарт</label>
                        <select name="standard" class="w-full bg-slate-900 border border-slate-600 rounded-2xl p-4">
                            <option value="pue">ПУЭ (Россия/СНГ)</option>
                            <option value="iec">IEC (Европа)</option>
                            <option value="nec">NEC (США)</option>
                        </select>
                    </div>
                    <div>
                        <label class="block text-slate-400 mb-2">Мощность (кВт)</label>
                        <input type="number" name="power" value="5.0" step="0.1" class="w-full bg-slate-900 border border-slate-600 rounded-2xl p-4">
                    </div>
                    <div>
                        <label class="block text-slate-400 mb-2">Напряжение (В)</label>
                        <select name="voltage" class="w-full bg-slate-900 border border-slate-600 rounded-2xl p-4">
                            <option value="220">220 В</option>
                            <option value="230">230 В</option>
                            <option value="380">380 В</option>
                            <option value="400">400 В</option>
                        </select>
                    </div>
                    <div>
                        <label class="block text-slate-400 mb-2">Фазы</label>
                        <select name="phases" id="phases" onchange="updateScheme()" class="w-full bg-slate-900 border border-slate-600 rounded-2xl p-4">
                            <option value="1">1 фаза</option>
                            <option value="3">3 фазы</option>
                        </select>
                    </div>
                    <div>
                        <label class="block text-slate-400 mb-2">Материал</label>
                        <select name="material" class="w-full bg-slate-900 border border-slate-600 rounded-2xl p-4">
                            <option value="Медь (Cu)">Медь (Cu)</option>
                            <option value="Алюминий (Al)">Алюминий (Al)</option>
                        </select>
                    </div>
                    <div>
                        <label class="block text-slate-400 mb-2">Способ прокладки</label>
                        <select name="laying" class="w-full bg-slate-900 border border-slate-600 rounded-2xl p-4">
                            <option value="На воздухе">На воздухе</option>
                            <option value="В трубе">В трубе</option>
                            <option value="В земле">В земле</option>
                        </select>
                    </div>
                    <div>
                        <label class="block text-slate-400 mb-2">Длина линии (м)</label>
                        <input type="number" name="length" value="25" step="1" class="w-full bg-slate-900 border border-slate-600 rounded-2xl p-4">
                    </div>
                    <div class="md:col-span-3">
                        <label class="flex items-center gap-3 text-lg cursor-pointer">
                            <input type="checkbox" name="is_motor" class="w-6 h-6 accent-orange-500">
                            <span>Это электродвигатель (учитывать пусковые токи)</span>
                        </label>
                    </div>
                    <div class="md:col-span-3">
                        <button type="submit" class="w-full py-8 text-2xl font-bold bg-gradient-to-r from-blue-600 to-indigo-600 rounded-3xl hover:brightness-110 transition">
                            Рассчитать
                        </button>
                    </div>
                </form>

                <div id="scheme" class="mt-10 flex justify-center"></div>
                <div id="result1" class="mt-10"></div>
            </div>
        </div>

        <!-- TAB 2 -->
        <div id="tab2" class="tab-content hidden">
            <div class="glass rounded-3xl p-12 max-w-5xl mx-auto">
                <form hx-post="/protection/" hx-target="#result2" class="space-y-10">
                    <div class="grid grid-cols-1 md:grid-cols-2 gap-10">
                        <div>
                            <label class="block text-slate-400 mb-2">Ток нагрузки (А)</label>
                            <input type="number" name="current" value="16" class="w-full bg-slate-900 border border-slate-600 rounded-2xl p-4">
                        </div>
                        <div>
                            <label class="block text-slate-400 mb-2">Тип нагрузки</label>
                            <select name="load_type" class="w-full bg-slate-900 border border-slate-600 rounded-2xl p-4">
                                <option value="Розеточная группа">Розеточная группа</option>
                                <option value="Электроплита">Электроплита</option>
                                <option value="Духовка">Духовка</option>
                                <option value="Стиральная машина">Стиральная машина</option>
                                <option value="Водонагреватель">Водонагреватель</option>
                                <option value="Освещение">Освещение</option>
                                <option value="Насос">Насос</option>
                                <option value="Сауна">Сауна / Баня</option>
                                <option value="Бассейн">Бассейн</option>
                            </select>
                        </div>
                    </div>
                    <div class="flex gap-10">
                        <label class="flex items-center gap-3">
                            <input type="checkbox" name="is_wet" class="w-6 h-6"> Влажное помещение
                        </label>
                        <label class="flex items-center gap-3">
                            <input type="checkbox" name="is_critical" class="w-6 h-6"> Особо опасное
                        </label>
                    </div>
                    <button type="submit" class="w-full py-8 text-2xl font-bold bg-gradient-to-r from-emerald-600 to-teal-600 rounded-3xl">
                        Подобрать УЗО и защиту
                    </button>
                </form>
                <div id="result2" class="mt-10"></div>
            </div>
        </div>
    </div>

    <button onclick="showFormulas()" class="fixed bottom-8 right-8 bg-slate-800 hover:bg-slate-700 px-8 py-5 rounded-2xl text-lg font-medium shadow-2xl flex items-center gap-3">
        <i class="fas fa-calculator"></i> Формулы и справка
    </button>

<script>
function showTab(n) {
    document.querySelectorAll('.tab-content').forEach(el => el.classList.add('hidden'));
    document.getElementById('tab'+n).classList.remove('hidden');
    document.querySelectorAll('.tab-btn').forEach(el => el.classList.remove('active', 'border-b-4', 'border-blue-500'));
    document.getElementById('btn'+n).classList.add('active', 'border-b-4', 'border-blue-500');
}
function updateScheme() {
    const phases = document.getElementById('phases').value;
    let svg = phases === "1" ? 
        `<svg width="380" height="140" viewBox="0 0 380 140"><rect x="40" y="40" width="300" height="60" rx="15" stroke="#60a5fa" stroke-width="18"/><text x="85" y="85" fill="white" font-size="28">L</text><text x="190" y="85" fill="white" font-size="28">N</text><text x="290" y="85" fill="#67e8f9" font-size="28">PE</text></svg>` :
        `<svg width="480" height="160" viewBox="0 0 480 160"><rect x="40" y="40" width="400" height="80" rx="20" stroke="#60a5fa" stroke-width="22"/><text x="80" y="95" fill="white" font-size="26">L1</text><text x="170" y="95" fill="white" font-size="26">L2</text><text x="260" y="95" fill="white" font-size="26">L3</text><text x="340" y="95" fill="#fde047" font-size="26">N</text><text x="410" y="95" fill="#67e8f9" font-size="26">PE</text></svg>`;
    document.getElementById('scheme').innerHTML = svg;
}
function showFormulas() {
    alert("Основные формулы ElectroCalc:\\n\\nТок: I = P × 1000 / (U × cosφ)\\ncosφ = 0.95");
}
updateScheme();
</script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
async def home():
    return HTML_CONTENT

# ====================== РАСЧЁТЫ ======================
@app.post("/calculate/", response_class=HTMLResponse)
async def calculate(
    power: float = Form(...),
    voltage: int = Form(...),
    phases: int = Form(...),
    material: str = Form(...),
    length: float = Form(...),
    standard: str = Form(...),
    laying: str = Form("На воздухе"),
    is_motor: bool = Form(False)
):
    mat_short = "Cu" if "Медь" in material else "Al"
    current = calculate_current(power, voltage, phases)
    breaker = select_breaker(current, standard)
    section = recommend_section(current, standard, mat_short, laying)
    v_drop, percent = calculate_voltage_drop(current, length, float(section), voltage, phases, mat_short)

    motor_warning = """
    <div class="mt-6 p-6 bg-amber-900/50 border border-amber-500 rounded-2xl text-amber-300">
        <strong>⚠️ Внимание!</strong> Пусковой ток может быть в 5–7 раз выше.<br>
        Рекомендуется автомат характеристики <strong>D</strong>.
    </div>
    """ if is_motor else ""

    return f"""
    <div class="grid grid-cols-2 md:grid-cols-4 gap-6 mt-8">
        <div class="glass result-card rounded-2xl p-8 text-center"><p class="text-slate-400">Ток</p><p class="text-5xl font-bold mt-3">{current:.2f} А</p></div>
        <div class="glass result-card rounded-2xl p-8 text-center border border-emerald-400"><p class="text-slate-400">Автомат</p><p class="text-5xl font-bold text-emerald-400 mt-3">{breaker} А</p></div>
        <div class="glass result-card rounded-2xl p-8 text-center border border-amber-400"><p class="text-slate-400">Сечение</p><p class="text-5xl font-bold text-amber-400 mt-3">{section} мм²</p></div>
        <div class="glass result-card rounded-2xl p-8 text-center border border-sky-400"><p class="text-slate-400">Потеря U</p><p class="text-5xl font-bold text-sky-400 mt-3">{percent}%</p></div>
    </div>
    {motor_warning}
    """

@app.post("/protection/", response_class=HTMLResponse)
async def protection(current: float = Form(...), load_type: str = Form(...), is_wet: bool = Form(False), is_critical: bool = Form(False)):
    rec = recommend_protection(current, load_type, is_wet, is_critical, False)
    html = '<div class="grid gap-6">'
    for key, value in rec.items():
        html += f'<div class="glass rounded-2xl p-8"><strong class="text-emerald-400 text-2xl">{key}:</strong><p class="mt-3 text-xl">{value}</p></div>'
    html += '</div>'
    return html

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)