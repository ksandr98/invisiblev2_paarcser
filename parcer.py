

import asyncio
import json
import random
import csv
import os
import subprocess
import time
import ctypes
from datetime import datetime

VK_CONTROL = 0x11
KEYEVENTF_KEYUP = 0x0002

def switch_to_tab_os(tab_number):
    vk_number = 0x30 + tab_number
    ctypes.windll.user32.keybd_event(VK_CONTROL, 0, 0, 0)
    time.sleep(0.05)
    ctypes.windll.user32.keybd_event(vk_number, 0, 0, 0)
    time.sleep(0.05)
    ctypes.windll.user32.keybd_event(vk_number, 0, KEYEVENTF_KEYUP, 0)
    time.sleep(0.05)
    ctypes.windll.user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
    time.sleep(0.5)

try:
    import aiohttp
    import websockets
except ImportError:
    print("Installing dependencies...")
    os.system("pip install aiohttp websockets")
    import aiohttp
    import websockets

PAGE_URL = "https://nsso.ru/check_policy/gop/inn/"
EDGE_DEBUG_PORT = 9222
INN_FILE = "inn_1000.txt"
CONTRACTS_FILE = "contracts.csv"
NO_CONTRACTS_FILE = "no_contracts.csv"
PROGRESS_FILE = "progress.txt"

YOUTUBE_URL = "https://www.youtube.com/@varlamov"

background_tabs = {
    'youtube': None
}

def log(msg):
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] {msg}", flush=True)

class CDPClient:
    def __init__(self):
        self.ws = None
        self.msg_id = 0
        self.main_tab_id = None

    async def connect(self):
        async with aiohttp.ClientSession() as session:
            async with session.get(f"http://localhost:{EDGE_DEBUG_PORT}/json") as resp:
                tabs = await resp.json()
        if not tabs:
            raise Exception("No tabs found")
        self.main_tab_id = tabs[0]["id"]
        ws_url = tabs[0]["webSocketDebuggerUrl"]
        log(f"Connecting: {ws_url[:50]}...")
        self.ws = await websockets.connect(ws_url, max_size=50*1024*1024)
        log("Connected to Edge DevTools Protocol")

    async def reconnect_to_tab(self, tab_id):
        if self.ws:
            await self.ws.close()
        async with aiohttp.ClientSession() as session:
            async with session.get(f"http://localhost:{EDGE_DEBUG_PORT}/json") as resp:
                tabs = await resp.json()
        for tab in tabs:
            if tab["id"] == tab_id:
                self.ws = await websockets.connect(tab["webSocketDebuggerUrl"], max_size=50*1024*1024)
                return True
        return False

    async def get_tabs(self):
        async with aiohttp.ClientSession() as session:
            async with session.get(f"http://localhost:{EDGE_DEBUG_PORT}/json") as resp:
                return await resp.json()

    async def close_tab(self, tab_id):
        async with aiohttp.ClientSession() as session:
            async with session.get(f"http://localhost:{EDGE_DEBUG_PORT}/json/close/{tab_id}") as resp:
                return resp.status == 200

    async def send(self, method, params=None):
        self.msg_id += 1
        msg = {"id": self.msg_id, "method": method}
        if params:
            msg["params"] = params
        await self.ws.send(json.dumps(msg))
        while True:
            response = await self.ws.recv()
            data = json.loads(response)
            if data.get("id") == self.msg_id:
                if "error" in data:
                    log(f"CDP Error: {data['error']}")
                return data

    async def evaluate(self, expression):
        result = await self.send("Runtime.evaluate", {
            "expression": expression,
            "returnByValue": True,
            "awaitPromise": True
        })
        return result.get("result", {}).get("result", {}).get("value")

    async def navigate(self, url):
        await self.send("Page.enable")
        await self.send("Network.enable")
        await self.send("Page.navigate", {"url": url})
        await asyncio.sleep(4)

    async def mouse_move(self, x, y):
        await self.send("Input.dispatchMouseEvent", {
            "type": "mouseMoved",
            "x": x,
            "y": y
        })

    async def mouse_click(self, x, y):
        await self.send("Input.dispatchMouseEvent", {
            "type": "mousePressed",
            "x": x,
            "y": y,
            "button": "left",
            "clickCount": 1
        })
        await asyncio.sleep(0.05)
        await self.send("Input.dispatchMouseEvent", {
            "type": "mouseReleased",
            "x": x,
            "y": y,
            "button": "left",
            "clickCount": 1
        })

    async def type_text(self, text):
        for char in text:
            await self.send("Input.dispatchKeyEvent", {
                "type": "keyDown",
                "text": char
            })
            await asyncio.sleep(random.uniform(0.03, 0.08))
            await self.send("Input.dispatchKeyEvent", {
                "type": "keyUp",
                "text": char
            })
            await asyncio.sleep(random.uniform(0.02, 0.05))

    async def scroll(self, delta_y):
        await self.send("Input.dispatchMouseEvent", {
            "type": "mouseWheel",
            "x": 500,
            "y": 400,
            "deltaX": 0,
            "deltaY": delta_y
        })

    async def close(self):
        if self.ws:
            await self.ws.close()

async def simulate_human_behavior(cdp, duration_sec=15):
    log(f"Simulating human behavior for {duration_sec} seconds...")
    start_time = asyncio.get_event_loop().time()
    x, y = 500, 400
    movements = 0
    scrolls = 0

    while asyncio.get_event_loop().time() - start_time < duration_sec:
        action = random.choices(
            ["move", "scroll", "pause"],
            weights=[70, 15, 15]
        )[0]

        if action == "move":
            target_x = random.randint(100, 1200)
            target_y = random.randint(100, 700)
            steps = random.randint(5, 15)
            for i in range(steps):
                progress = (i + 1) / steps
                ease = progress * progress * (3 - 2 * progress)
                current_x = int(x + (target_x - x) * ease)
                current_y = int(y + (target_y - y) * ease)
                current_x += random.randint(-3, 3)
                current_y += random.randint(-3, 3)
                await cdp.mouse_move(current_x, current_y)
                await asyncio.sleep(random.uniform(0.01, 0.03))
            x, y = target_x, target_y
            movements += 1

        elif action == "scroll":
            delta = random.choice([-100, -50, 50, 100])
            await cdp.scroll(delta)
            scrolls += 1
            await asyncio.sleep(random.uniform(0.1, 0.3))

        else:
            await asyncio.sleep(random.uniform(0.3, 0.8))

        elapsed = int(asyncio.get_event_loop().time() - start_time)
        if movements % 10 == 0:
            print(f"\r  Progress: {elapsed}s / {duration_sec}s | moves: {movements} | scrolls: {scrolls}", end="", flush=True)

    print()
    log(f"Behavior simulation done: {movements} moves, {scrolls} scrolls")

async def open_new_tab(cdp, url):
    tabs_before = await cdp.get_tabs()
    tabs_before_ids = [t["id"] for t in tabs_before]

    await cdp.evaluate(f'''
        (function() {{
            var a = document.createElement('a');
            a.href = "{url}";
            a.target = "_blank";
            a.rel = "noopener";
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
        }})()
    ''')

    await asyncio.sleep(3)

    tabs_after = await cdp.get_tabs()
    for tab in tabs_after:
        if tab["id"] not in tabs_before_ids:
            log(f"  Opened new tab: {tab['id']}")
            return tab["id"]

    log("  Failed to open new tab")
    return None

async def warmup_browser(cdp):
    global background_tabs
    log("=" * 60)
    log("WARMUP: Starting browser warmup phase...")
    log("=" * 60)

    log("Navigating to Google first...")
    await cdp.navigate("https://www.google.com")
    await asyncio.sleep(2)
    await simulate_human_behavior(cdp, duration_sec=random.randint(10, 15))

    log("Opening YouTube (Varlamov channel)...")
    background_tabs['youtube'] = await open_new_tab(cdp, YOUTUBE_URL)
    if background_tabs['youtube']:
        switch_to_tab_os(2)
        await cdp.reconnect_to_tab(background_tabs['youtube'])
        await asyncio.sleep(2)

        log("Browsing YouTube for 40-60 seconds...")
        await simulate_human_behavior(cdp, duration_sec=random.randint(40, 60))

        video_link = await cdp.evaluate('''
            (function() {
                var videos = document.querySelectorAll('a#video-title');
                if (videos.length > 0) {
                    var idx = Math.floor(Math.random() * Math.min(5, videos.length));
                    return videos[idx].href;
                }
                return null;
            })()
        ''')

        if video_link:
            log(f"Clicking on a video...")
            await cdp.navigate(video_link)
            await asyncio.sleep(3)
            log("Watching video for 30-50 seconds...")
            await simulate_human_behavior(cdp, duration_sec=random.randint(30, 50))

    log("Returning to main tab and navigating to target site...")
    switch_to_tab_os(1)
    await cdp.reconnect_to_tab(cdp.main_tab_id)
    await asyncio.sleep(1)
    await cdp.navigate(PAGE_URL)
    await asyncio.sleep(3)

    log("=" * 60)
    log("WARMUP COMPLETE! Starting parser...")
    log("=" * 60)

    with open("warmup_done.flag", "w") as f:
        f.write("1")

async def get_element_position(cdp, selector):
    result = await cdp.evaluate(f'''
        (function() {{
            var el = document.querySelector('{selector}');
            if (!el) return null;
            var rect = el.getBoundingClientRect();
            return {{
                x: rect.left + rect.width / 2,
                y: rect.top + rect.height / 2,
                width: rect.width,
                height: rect.height
            }};
        }})()
    ''')
    return result

async def parse_contracts_js(cdp, inn, name):
    result = await cdp.evaluate('''
        (function() {
            var result = {
                check_date: '',
                report_date: '',
                contracts: []
            };

            var allTables = document.querySelectorAll('table');
            for (var t = 0; t < allTables.length; t++) {
                var tbl = allTables[t];
                var text = tbl.innerText;
                if (text.indexOf('Дата, на которую проверяется') !== -1) {
                    var rows = tbl.querySelectorAll('tr');
                    for (var r = 0; r < rows.length; r++) {
                        var cells = rows[r].querySelectorAll('td');
                        if (cells.length >= 2) {
                            var label = cells[0].innerText.trim();
                            var value = cells[1].innerText.trim();
                            if (label.indexOf('Дата, на которую проверяется') !== -1) {
                                result.check_date = value;
                            }
                            if (label.indexOf('Дата формирования справки') !== -1) {
                                result.report_date = value;
                            }
                        }
                    }
                    break;
                }
            }

            var tables = document.querySelectorAll('table.table-simple2');

            for (var i = 0; i < tables.length; i++) {
                var table = tables[i];
                var rows = table.querySelectorAll('tr');
                if (rows.length < 2) continue;

                var firstRow = rows[0];
                var cells = firstRow.querySelectorAll('td');
                if (cells.length < 2) continue;

                var headerText = cells[0].innerText.trim();
                if (headerText.indexOf('Информация по договору') === -1) continue;

                var contractData = {};
                contractData['contract_num'] = cells[1].innerText.trim();

                for (var j = 1; j < rows.length; j++) {
                    var rowCells = rows[j].querySelectorAll('td');
                    if (rowCells.length >= 2) {
                        var key = rowCells[0].innerText.trim().replace(':', '');
                        var value = rowCells[1].innerText.trim();
                        contractData[key] = value;
                    }
                }

                var nextTable = tables[i + 1];
                var vehicles = [];
                if (nextTable) {
                    var th = nextTable.querySelector('th[colspan="7"]');
                    if (th) {
                        var transportType = th.innerText.trim();
                        var vRows = nextTable.querySelectorAll('tr');
                        for (var k = 2; k < vRows.length; k++) {
                            var vCells = vRows[k].querySelectorAll('td');
                            if (vCells.length >= 7) {
                                vehicles.push({
                                    transport_type: transportType,
                                    num: vCells[0].innerText.trim(),
                                    brand: vCells[1].innerText.trim(),
                                    model: vCells[2].innerText.trim(),
                                    plate: vCells[3].innerText.trim(),
                                    plate_std: vCells[4].innerText.trim(),
                                    seats: vCells[5].innerText.trim(),
                                    capacity: vCells[6].innerText.trim()
                                });
                            }
                        }
                        i++;
                    }
                }

                result.contracts.push({
                    contract: contractData,
                    vehicles: vehicles
                });
            }
            return result;
        })()
    ''')

    parsed = []
    if not result:
        return parsed

    check_date = result.get('check_date', '')
    report_date = result.get('report_date', '')
    contracts_list = result.get('contracts', [])

    log(f"  Found {len(contracts_list)} contracts in HTML")
    log(f"  Check date: {check_date}, Report date: {report_date}")

    for item in contracts_list:
        contract = item.get('contract', {})
        vehicles = item.get('vehicles', [])

        contract_num = contract.get('contract_num', '')
        start_date = contract.get('Дата начала ответственности', '')
        end_date = contract.get('Дата окончания ответственности', '')
        insurance_company = contract.get('Страховая компания', '')
        insured = contract.get('Страхователь', '')
        insured_inn = contract.get('ИНН страхователя', '')
        insured_kpp = contract.get('КПП страхователя', '')
        victims = contract.get('Количество потерпевших', '')
        ds_number = contract.get('Номер дополнительного соглашения (ДС)', '')

        if vehicles:
            for v in vehicles:
                parsed.append({
                    'ИНН': inn,
                    'Название': name,
                    'Дата_проверки': check_date,
                    'Дата_формирования': report_date,
                    'Номер_договора': contract_num,
                    'Доп_соглашение': ds_number,
                    'Дата_начала': start_date,
                    'Дата_окончания': end_date,
                    'Страховая_компания': insurance_company,
                    'Страхователь': insured,
                    'ИНН_страхователя': insured_inn,
                    'КПП_страхователя': insured_kpp,
                    'Количество_потерпевших': victims,
                    'Вид_перевозки': v.get('transport_type', ''),
                    'Марка_ТС': v.get('brand', ''),
                    'Модель_ТС': v.get('model', ''),
                    'Гос_знак': v.get('plate', ''),
                    'Гос_знак_стандарт': v.get('plate_std', ''),
                    'Посадочных_мест': v.get('seats', ''),
                    'Пассажировместимость': v.get('capacity', '')
                })
        else:
            parsed.append({
                'ИНН': inn,
                'Название': name,
                'Дата_проверки': check_date,
                'Дата_формирования': report_date,
                'Номер_договора': contract_num,
                'Доп_соглашение': ds_number,
                'Дата_начала': start_date,
                'Дата_окончания': end_date,
                'Страховая_компания': insurance_company,
                'Страхователь': insured,
                'ИНН_страхователя': insured_inn,
                'КПП_страхователя': insured_kpp,
                'Количество_потерпевших': victims,
                'Вид_перевозки': '',
                'Марка_ТС': '',
                'Модель_ТС': '',
                'Гос_знак': '',
                'Гос_знак_стандарт': '',
                'Посадочных_мест': '',
                'Пассажировместимость': ''
            })

    return parsed

async def process_inn(cdp, inn, name):
    log(f"Processing INN: {inn} - {name}")

    tabs_before = await cdp.get_tabs()
    tabs_before_ids = [t["id"] for t in tabs_before]

    await cdp.navigate(PAGE_URL)

    log("Starting human behavior simulation...")
    await simulate_human_behavior(cdp, duration_sec=12)

    inn_pos = await get_element_position(cdp, "#sDocNo_INN")
    if inn_pos:
        log(f"Clicking INN field at ({inn_pos['x']}, {inn_pos['y']})")
        await cdp.mouse_click(int(inn_pos['x']), int(inn_pos['y']))
        await asyncio.sleep(0.3)

        await cdp.evaluate("document.getElementById('sDocNo_INN').value = ''")
        await asyncio.sleep(0.1)

        log(f"Typing INN: {inn}")
        await cdp.type_text(inn)
        await asyncio.sleep(0.5)
    else:
        log("INN field not found, using JS fallback")
        await cdp.evaluate(f'document.getElementById("sDocNo_INN").value = "{inn}"')

    today = datetime.now().strftime("%d.%m.%Y")
    date_pos = await get_element_position(cdp, 'input[name="fact_date"]')
    if date_pos:
        await cdp.mouse_click(int(date_pos['x']), int(date_pos['y']))
        await asyncio.sleep(0.2)
        await cdp.evaluate(f'document.querySelector(\'input[name="fact_date"]\').value = "{today}"')

    await asyncio.sleep(1)

    log("More mouse movements before submit...")
    await simulate_human_behavior(cdp, duration_sec=5)

    submit_pos = await get_element_position(cdp, 'input[name="SUBMIT_CheckInsuranceFactForm"]')
    if submit_pos:
        log(f"Clicking submit at ({submit_pos['x']}, {submit_pos['y']})")

        for _ in range(3):
            rand_x = submit_pos['x'] + random.randint(-100, 100)
            rand_y = submit_pos['y'] + random.randint(-50, 50)
            await cdp.mouse_move(int(rand_x), int(rand_y))
            await asyncio.sleep(0.1)

        await cdp.mouse_move(int(submit_pos['x']), int(submit_pos['y']))
        await asyncio.sleep(0.2)
        await cdp.mouse_click(int(submit_pos['x']), int(submit_pos['y']))
    else:
        log("Submit button not found")
        return "BUTTON_NOT_FOUND", []

    log("Waiting for response...")
    await asyncio.sleep(6)

    text = await cdp.evaluate("document.body.innerText")
    text = str(text) if text else ""

    if "Защита от спама не пройдена" in text:
        log("RESULT: CAPTCHA_REJECTED")
        return "CAPTCHA_REJECTED", []

    spravka_link = await cdp.evaluate('''
        (function() {
            var link = document.querySelector('a.form_button.check');
            if (link) {
                var rect = link.getBoundingClientRect();
                return {
                    href: link.href,
                    x: rect.left + rect.width / 2,
                    y: rect.top + rect.height / 2
                };
            }
            var links = document.querySelectorAll('a');
            for (var i = 0; i < links.length; i++) {
                var text = links[i].textContent.toLowerCase();
                if (text.includes('справка по инн') || text.includes('справка по ИНН')) {
                    var rect = links[i].getBoundingClientRect();
                    return {
                        href: links[i].href,
                        x: rect.left + rect.width / 2,
                        y: rect.top + rect.height / 2
                    };
                }
            }
            return null;
        })()
    ''')

    if not spravka_link:
        log("СПРАВКА ПО ИНН link not found")
        snippet = text[:300] if text else "empty"
        log(f"Page snippet: {snippet}")
        return "UNKNOWN", []

    log(f"Clicking СПРАВКА ПО ИНН at ({spravka_link['x']}, {spravka_link['y']})")
    await cdp.mouse_click(int(spravka_link['x']), int(spravka_link['y']))

    await asyncio.sleep(3)

    tabs_after = await cdp.get_tabs()
    new_tab_id = None
    for tab in tabs_after:
        if tab["id"] not in tabs_before_ids:
            new_tab_id = tab["id"]
            break

    if not new_tab_id:
        log("New tab not found, checking current page")
        text = await cdp.evaluate("document.body.innerText")
        text = str(text) if text else ""
        if "Информация по договору" in text:
            contracts = await parse_contracts_js(cdp, inn, name)
            log(f"  Parsed {len(contracts)} vehicle records")
            return "SUCCESS", contracts
        return "UNKNOWN", []

    log(f"Switching to new tab: {new_tab_id}")
    await cdp.reconnect_to_tab(new_tab_id)
    await asyncio.sleep(2)

    html = await cdp.evaluate("document.body.innerHTML")
    text = await cdp.evaluate("document.body.innerText")
    html = str(html) if html else ""
    text = str(text) if text else ""

    contracts = []

    if "не найден" in text.lower() and "Информация по договору" not in text:
        log("RESULT: NO_DATA (no contracts found)")
        log(f"Closing new tab and returning to main tab")
        await cdp.close_tab(new_tab_id)
        await asyncio.sleep(0.5)
        await cdp.reconnect_to_tab(cdp.main_tab_id)
        return "NO_DATA", []

    if "Информация по договору" in text or "Справка о договорах" in text:
        log("RESULT: SUCCESS!")
        contracts = await parse_contracts_js(cdp, inn, name)
        log(f"  Parsed {len(contracts)} vehicle records")

    log(f"Closing new tab and returning to main tab")
    await cdp.close_tab(new_tab_id)
    await asyncio.sleep(0.5)
    await cdp.reconnect_to_tab(cdp.main_tab_id)

    if contracts:
        return "SUCCESS", contracts
    else:
        return "NO_DATA", []

def load_progress():
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE, 'r') as f:
            return int(f.read().strip())
    return 0

def save_progress(index):
    with open(PROGRESS_FILE, 'w') as f:
        f.write(str(index))

def init_csv_files():
    if not os.path.exists(CONTRACTS_FILE):
        with open(CONTRACTS_FILE, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'ИНН', 'Название', 'Дата_проверки', 'Дата_формирования', 'Номер_договора',
                'Доп_соглашение', 'Дата_начала', 'Дата_окончания', 'Страховая_компания',
                'Страхователь', 'ИНН_страхователя', 'КПП_страхователя', 'Количество_потерпевших',
                'Вид_перевозки', 'Марка_ТС', 'Модель_ТС', 'Гос_знак', 'Гос_знак_стандарт',
                'Посадочных_мест', 'Пассажировместимость'
            ])
            writer.writeheader()

    if not os.path.exists(NO_CONTRACTS_FILE):
        with open(NO_CONTRACTS_FILE, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=['ИНН', 'Название', 'Причина'])
            writer.writeheader()

def append_contracts(contracts):
    with open(CONTRACTS_FILE, 'a', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=[
            'ИНН', 'Название', 'Дата_проверки', 'Дата_формирования', 'Номер_договора',
            'Доп_соглашение', 'Дата_начала', 'Дата_окончания', 'Страховая_компания',
            'Страхователь', 'ИНН_страхователя', 'КПП_страхователя', 'Количество_потерпевших',
            'Вид_перевозки', 'Марка_ТС', 'Модель_ТС', 'Гос_знак', 'Гос_знак_стандарт',
            'Посадочных_мест', 'Пассажировместимость'
        ])
        for c in contracts:
            writer.writerow(c)

def append_no_contract(inn, name, reason):
    with open(NO_CONTRACTS_FILE, 'a', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=['ИНН', 'Название', 'Причина'])
        writer.writerow({'ИНН': inn, 'Название': name, 'Причина': reason})

def start_edge():
    log("Killing all Edge processes...")
    subprocess.run(['taskkill', '/F', '/IM', 'msedge.exe'], capture_output=True)
    time.sleep(3)

    log("Starting Edge with debug port...")
    edge_path = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    subprocess.Popen([
        edge_path,
        '--remote-debugging-port=9222',
        '--user-data-dir=C:\\edge_mobile',
        '--disable-popup-blocking'
    ])
    time.sleep(5)
    log("Edge started!")

async def main():
    log("=" * 60)
    log("NSSO.RU Parser - Edge CDP")
    log("=" * 60)
    log("")

    if not os.path.exists(INN_FILE):
        log(f"ERROR: File {INN_FILE} not found!")
        input("Press Enter to exit...")
        return

    with open(INN_FILE, 'r', encoding='utf-8') as f:
        lines = f.readlines()[1:]

    inn_list = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        parts = line.split('\t')
        inn = parts[0].strip()
        name = parts[1].strip() if len(parts) > 1 else ""
        inn_list.append((inn, name))

    log(f"Loaded {len(inn_list)} INNs from {INN_FILE}")

    if os.path.exists("warmup_done.flag"):
        os.remove("warmup_done.flag")

    start_index = load_progress()
    if start_index > 0:
        log(f"Resuming from index {start_index}")

    init_csv_files()

    start_edge()

    cdp = CDPClient()
    try:
        await cdp.connect()
    except Exception as e:
        log(f"ERROR: {e}")
        log("")
        log("Cannot connect. Make sure Edge is running with --remote-debugging-port=9222")
        input("Press Enter to exit...")
        return

    await warmup_browser(cdp)

    stats = {'success': 0, 'no_data': 0, 'captcha_fail': 0, 'error': 0}
    consecutive_captcha_fails = 0

    try:
        for i in range(start_index, len(inn_list)):
            inn, name = inn_list[i]
            log("")
            log("=" * 60)
            log(f"[{i+1}/{len(inn_list)}] INN: {inn}")
            log("=" * 60)

            retry_count = 0
            max_retries = 3
            inn_captcha_failed = False

            while retry_count < max_retries:
                try:
                    status, contracts = await process_inn(cdp, inn, name)

                    if status == "SUCCESS":
                        append_contracts(contracts)
                        stats['success'] += 1
                        log(f"  -> SUCCESS: {len(contracts)} vehicle records saved")
                        consecutive_captcha_fails = 0
                        break
                    elif status == "NO_DATA":
                        append_no_contract(inn, name, "Нет данных")
                        stats['no_data'] += 1
                        consecutive_captcha_fails = 0
                        break
                    elif status == "CAPTCHA_REJECTED":
                        retry_count += 1
                        if retry_count < max_retries:
                            log(f"  -> CAPTCHA REJECTED, retry {retry_count}/{max_retries}")
                            await asyncio.sleep(5)
                        else:
                            append_no_contract(inn, name, "Капча не пройдена")
                            stats['captcha_fail'] += 1
                            log(f"  -> CAPTCHA FAILED after {max_retries} attempts")
                            inn_captcha_failed = True
                    else:
                        retry_count += 1
                        if retry_count >= max_retries:
                            append_no_contract(inn, name, "Неизвестная ошибка")
                            stats['error'] += 1

                except Exception as e:
                    retry_count += 1
                    log(f"  -> ERROR: {e}")
                    if retry_count >= max_retries:
                        append_no_contract(inn, name, str(e))
                        stats['error'] += 1

            if inn_captcha_failed:
                consecutive_captcha_fails += 1
                log(f"Consecutive captcha fails: {consecutive_captcha_fails}/3")
                if consecutive_captcha_fails >= 3:
                    log("=" * 60)
                    log("3 INNs in a row failed captcha! Pausing for 10 minutes...")
                    log("=" * 60)
                    await asyncio.sleep(600)
                    consecutive_captcha_fails = 0
                    log("Resuming after 10 minute pause...")

            save_progress(i + 1)

            log(f"Stats: success={stats['success']}, no_data={stats['no_data']}, captcha_fail={stats['captcha_fail']}, error={stats['error']}")

            await asyncio.sleep(random.uniform(2, 4))

    finally:
        await cdp.close()

    log("")
    log("=" * 60)
    log("FINISHED")
    log("=" * 60)
    log(f"Success: {stats['success']}")
    log(f"No data: {stats['no_data']}")
    log(f"Captcha fail: {stats['captcha_fail']}")
    log(f"Errors: {stats['error']}")
    log("=" * 60)

    input("Press Enter to exit...")

if __name__ == "__main__":
    asyncio.run(main())
