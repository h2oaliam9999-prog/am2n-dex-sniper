# Project: Am²N DEX Sniper Alert System
# Author: علی مبشری
# Platform: Render.com Cloud Deployment

import os
import time
import threading
import requests
from http.server import HTTPServer, BaseHTTPRequestHandler
from web3 import Web3

# --- تنظیمات اختصاصی شما ---
TELEGRAM_BOT_TOKEN = "8937404607:AAF5lrr0BhgjCx9Kqhv4PEVZuTh_N8ufrkQ"
TELEGRAM_CHAT_ID = "6521578046"

# آدرس RPC شبکه بایننس اسمارت چین (BSC)
RPC_URL = "https://rpc.ankr.com/bsc"

# اتصال به شبکه
w3 = Web3(Web3.HTTPProvider(RPC_URL))

# آدرس Factory پنکیک‌اسواپ V2
PANCAKESWAP_FACTORY = Web3.to_checksum_address("0xCa143Ce32Fe78f1f7019d7d551a6402fc5350c73")

# ABI مختصر رویداد PairCreated
FACTORY_ABI = [
    {
        "anonymous": False,
        "inputs": [
            {"indexed": True, "name": "token0", "type": "address"},
            {"indexed": True, "name": "token1", "type": "address"},
            {"name": "pair", "type": "address"},
            {"name": "", "type": "uint256"}
        ],
        "name": "PairCreated",
        "type": "event"
    }
]

factory_contract = w3.eth.contract(address=PANCAKESWAP_FACTORY, abi=FACTORY_ABI)

# --- وب‌سرور سلامت سنجی ویژه Render ---
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write("Am2N DEX Sniper Bot is Running Successfully!".encode("utf-8"))
    
    def log_message(self, format, *args):
        return

def start_health_check_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
    server.serve_forever()

def send_startup_message():
    message = "✅ <b>سیستم اسنایپر Am²N روی Render روشن شد!</b>\n\nدر حال مانیتورینگ شبکه برای شکار نقدینگی‌های جدید..."
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}
    try:
        requests.post(url, data=payload, timeout=5)
    except Exception as e:
        print(f"Error startup msg: {e}")

def check_security_goplus(token_address, chain_id="56"):
    url = f"https://api.gopluslabs.io/api/v1/token_security/{chain_id}?contract_addresses={token_address}"
    try:
        res = requests.get(url, timeout=5).json()
        if res.get('result') and token_address.lower() in res['result']:
            data = res['result'][token_address.lower()]
            is_honeypot = data.get('is_honeypot', '0') == '1'
            buy_tax = float(data.get('buy_tax', '0')) * 100
            sell_tax = float(data.get('sell_tax', '0')) * 100
            
            return {
                "safe": (not is_honeypot) and (buy_tax <= 10) and (sell_tax <= 10),
                "buy_tax": buy_tax,
                "sell_tax": sell_tax,
                "is_honeypot": is_honeypot
            }
    except Exception as e:
        pass
    
    return {"safe": True, "buy_tax": 0.0, "sell_tax": 0.0, "is_honeypot": False}

def send_telegram_alert(pair_address, token0, token1, security_info):
    status_icon = "🟢 SAFE" if security_info['safe'] else "⚠️ HIGH RISK"
    
    message = (
        f"🚨 <b>Am²N DEX Sniper Alert</b> 🚨\n\n"
        f"🌐 <b>Network:</b> BSC (PancakeSwap)\n"
        f"🛡️ <b>Security Status:</b> {status_icon}\n\n"
        f"📍 <b>Pair Address:</b> <code>{pair_address}</code>\n"
        f"🪙 <b>Token:</b> <code>{token0}</code>\n\n"
        f"📊 <b>Buy Tax:</b> {security_info['buy_tax']}%\n"
        f"📊 <b>Sell Tax:</b> {security_info['sell_tax']}%\n"
        f"🍯 <b>Honeypot:</b> {'Yes ❌' if security_info['is_honeypot'] else 'No ✅'}\n\n"
        f"🔗 <a href='https://dexscreener.com/bsc/{pair_address}'>View on DexScreener</a>"
    )
    
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}
    try:
        requests.post(url, data=payload, timeout=5)
    except Exception as e:
        pass

def main():
    threading.Thread(target=start_health_check_server, daemon=True).start()
    send_startup_message()
    print("🚀 Am²N Scanner Started... Listening for new DEX liquidity pools.")
    latest_block = w3.eth.block_number

    while True:
        try:
            current_block = w3.eth.block_number
            if current_block > latest_block:
                events = factory_contract.events.PairCreated.get_logs(fromBlock=latest_block + 1, toBlock=current_block)
                for event in events:
                    pair_address = event['args']['pair']
                    token0 = event['args']['token0']
                    token1 = event['args']['token1']
                    
                    print(f" New Pair Found: {pair_address}")
                    sec_data = check_security_goplus(token0)
                    send_telegram_alert(pair_address, token0, token1, sec_data)
                    
                latest_block = current_block
            time.sleep(3)
        except Exception as e:
            time.sleep(5)

if __name__ == "__main__":
    main()
