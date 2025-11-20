#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Instagram Username Checker API - FastAPI Version
API للتحقق من أسماء مستخدمي انستغرام - مفتوح للجميع
"""

import sys
sys.dont_write_bytecode = True

import requests
import random
import threading
import time
import os
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Dict, Any
import asyncio

# Configuration
INSTAGRAM_API_URL = 'https://i.instagram.com/api/v1/accounts/create/'

# Character sets
LETTERS = 'abcdefghijklmnopqrstuvwxyz'
DIGITS = '0123456789'
SYMBOLS = '._'
LETTERS_AND_DIGITS = LETTERS + DIGITS

# User agents
USER_AGENTS = [
    'Instagram 6.12.1 Android (30/11; 480dpi; 1080x2298; HONOR; ANY-LX2; HNANY-Q1; qcom; en_IQ)',
    'Instagram 10.20.0 Android (28/9; 420dpi; 1080x1920; Samsung; SM-G930F; heroqltesq; qcom; en_US)',
    'Instagram 9.7.0 Android (26/8; 480dpi; 1080x1920; OnePlus; ONEPLUS A6000; A6000; qcom; en_GB)',
]

# Headers
HEADERS_TEMPLATE = {
    'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
    'Accept-Language': 'en-US',
    'X-IG-Connection-Type': 'WIFI',
    'X-IG-Capabilities': 'AQ==',
    'Accept-Encoding': 'gzip',
}

# Global variables
checked_usernames = {}
stop_flag = False
lock = threading.Lock()

# FastAPI app
app = FastAPI(
    title="Instagram Username Checker API",
    description="API للتحقق من أسماء مستخدمي انستغرام المتاحة - مفتوح للجميع",
    version="1.0.0"
)

# CORS middleware to allow all origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # يسمح للجميع
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request/Response models
class CheckRequest(BaseModel):
    count: Optional[int] = 1
    length: Optional[int] = 5

class CheckResponse(BaseModel):
    success: bool
    available_usernames: list
    total_checked: int
    message: str

class UsernameCheckResponse(BaseModel):
    username: str
    available: bool
    message: str

class AutoUsernameGenerator:
    """يولد أسماء مستخدمين بحروف غير مكررة مع وجود نقطة أو شرطة سفلية."""
    
    def __init__(self, length=5):
        self.length = length
        self.generated_usernames = set()
    
    def is_valid_instagram_username(self, username):
        """يتحقق من كون اسم المستخدم يتبع قواعد انستغرام."""
        if len(username) != self.length:
            return False
        
        allowed_chars = set(LETTERS + DIGITS + SYMBOLS)
        if not all(char in allowed_chars for char in username):
            return False
        
        if username.startswith('.') or username.endswith('.'):
            return False
        
        if '..' in username or '._' in username or '_.' in username:
            return False
        
        if username[0] in DIGITS:
            return False
        
        # التأكد من وجود نقطة أو شرطة سفلية على الأقل
        if not any(char in SYMBOLS for char in username):
            return False
        
        return True
    
    def generate(self):
        """يولد اسم مستخدم بحروف غير مكررة مع وجود نقطة أو شرطة سفلية."""
        max_attempts = 20
        
        for _ in range(max_attempts):
            # إنشاء اسم مستخدم بطول 5 أحرف مع نقطة أو شرطة سفلية
            username = ""
            
            # الحرف الأول يجب أن يكون حرف
            username += random.choice(LETTERS)
            
            # باقي الأحرف (3 أحرف) مع إضافة نقطة أو شرطة سفلية في مكان عشوائي
            remaining_chars = 4  # إجمالي الطول 5، باقي 4 أحرف
            
            # تحديد موضع الرمز الخاص (نقطة أو شرطة سفلية)
            symbol_position = random.randint(1, remaining_chars - 1)  # لا في البداية ولا النهاية
            
            for i in range(remaining_chars):
                if i == symbol_position:
                    # إضافة رمز خاص
                    username += random.choice(SYMBOLS)
                else:
                    # إضافة حرف أو رقم عشوائي
                    username += random.choice(LETTERS_AND_DIGITS)
            
            if (username not in self.generated_usernames and 
                self.is_valid_instagram_username(username)):
                self.generated_usernames.add(username)
                return username
        
        # طريقة بديلة باستخدام الطابع الزمني مع إضافة رمز خاص
        timestamp = int(time.time() * 1000) % 1000
        base_name = f"{random.choice(LETTERS)}{timestamp:03d}"[:4]
        symbol = random.choice(SYMBOLS)
        
        # إدخال الرمز الخاص في موضع عشوائي
        insert_pos = random.randint(1, 3)
        username = base_name[:insert_pos] + symbol + base_name[insert_pos:]
        username = username[:self.length]
        
        self.generated_usernames.add(username)
        return username

class AutoInstagramChecker:
    """يدير طلبات API انستغرام."""
    
    def __init__(self):
        self.fixed_email = "abdo1@gmail.com"
        self.session = requests.Session()
        self.cache_expiry = {}
        self.cache_ttl = 3600
    
    def check_rate_limit(self):
        """يتحقق من وجود حد للمعدل."""
        test_data = {
            "email": self.fixed_email,
            "username": f"testchecklimit{random.randint(10000, 99999)}",
            "password": "Aa123456",
            "device_id": f"android-{uuid4()}",
            "guid": str(uuid4()),
        }
        
        headers = HEADERS_TEMPLATE.copy()
        headers['User-Agent'] = f'Instagram {random.choice(USER_AGENTS)}'
        
        try:
            response = self.session.post(INSTAGRAM_API_URL, headers=headers, data=test_data, timeout=5)
            return (response.status_code == 429 or 
                   '"rate_limit_error"' in response.text or 
                   '"spam"' in response.text)
        except requests.exceptions.RequestException:
            return True
    
    def check_username_availability(self, username):
        """يتحقق من توفر اسم المستخدم - مُحسّن للسرعة."""
        current_time = time.time()
        
        # فحص سريع للذاكرة المؤقتة
        if username in checked_usernames:
            if (username in self.cache_expiry and 
                current_time < self.cache_expiry[username]):
                return checked_usernames[username], "", None
        
        # يُجهز الطلب بأقل حمل ممكن
        headers = HEADERS_TEMPLATE.copy()
        headers['User-Agent'] = f'Instagram {random.choice(USER_AGENTS)}'
        
        data = {
            "email": self.fixed_email,
            "username": username,
            "password": f"Aa123456{username}",
            "device_id": f"android-{uuid4()}",
            "guid": str(uuid4()),
        }
        
        try:
            # وقت انتهاء أسرع للسرعة
            response = self.session.post(INSTAGRAM_API_URL, headers=headers, data=data, timeout=2)
            response_text = response.text
            
            # فحوصات سريعة
            if '"spam"' in response_text or 'rate_limit_error' in response_text:
                return False, response_text, "rate_limit"
            
            is_available = '"email_is_taken"' in response_text
            
            # ذاكرة مؤقتة بمدة أقصر للسرعة
            checked_usernames[username] = is_available
            self.cache_expiry[username] = current_time + 1800  # مخفض من 3600
            
            return is_available, response_text, None
            
        except requests.exceptions.RequestException as e:
            return False, "", str(e)

class APIChecker:
    """مدقق API الرئيسي - مُحسّن للسرعة."""
    
    def __init__(self):
        self.checker = AutoInstagramChecker()
        self.checked_count = 0
        
    async def check_single_username(self, username: str) -> Dict[str, Any]:
        """يفحص اسم مستخدم واحد."""
        is_available, response_text, error = self.checker.check_username_availability(username)
        self.checked_count += 1
        
        return {
            "username": username,
            "available": is_available,
            "error": error,
            "response_text": response_text
        }
    
    async def find_available_usernames(self, count: int = 1, length: int = 5) -> Dict[str, Any]:
        """يبحث عن أسماء مستخدمين متاحة مع وجود نقطة أو شرطة سفلية."""
        generator = AutoUsernameGenerator(length)
        available_usernames = []
        
        # فحص حد المعدل السريع
        if self.checker.check_rate_limit():
            return {
                "success": False,
                "available_usernames": [],
                "total_checked": 0,
                "message": "تم الوصول إلى حد المعدل. يرجى المحاولة مرة أخرى لاحقًا."
            }
        
        start_time = time.time()
        max_attempts = count * 150  # زيادة المحاولات بسبب صعوبة توليد أسماء تحتوي على رموز
        
        for attempt in range(max_attempts):
            if len(available_usernames) >= count:
                break
                
            username = generator.generate()
            result = await self.check_single_username(username)
            
            if result["available"]:
                available_usernames.append(username)
            
            # تأخير بسيط لتجنب حد المعدل
            await asyncio.sleep(0.1)
        
        return {
            "success": True,
            "available_usernames": available_usernames,
            "total_checked": self.checked_count,
            "message": f"تم العثور على {len(available_usernames)} اسم مستخدم من أصل {count} خلال {time.time() - start_time:.2f} ثانية"
        }

# إنشاء مثيل مدقق API
api_checker = APIChecker()

# نقاط النهاية (Endpoints)
@app.get("/")
async def root():
    """صفحة الترحيب."""
    return {
        "message": "مرحبًا بكم في Instagram Username Checker API",
        "version": "1.0.0",
        "endpoints": {
            "GET /check": "يبحث عن أسماء مستخدمين متاحة",
            "GET /check/{username}": "يفحص اسم مستخدم معين",
            "GET /status": "حالة الخدمة"
        },
        "note": "هذه الخدمة مفتوحة للجميع بدون قيود - الآن يولد أسماء تحتوي على نقطة أو شرطة سفلية"
    }

@app.get("/status")
async def get_status():
    """حالة الخدمة."""
    return {
        "status": "يعمل",
        "checked_usernames_count": len(checked_usernames),
        "rate_limit_check": not api_checker.checker.check_rate_limit(),
        "note": "الآن يولد أسماء مستخدمين بطول 5 أحرف تحتوي على نقطة أو شرطة سفلية"
    }

@app.get("/check/{username}")
async def check_specific_username(username: str):
    """يفحص اسم مستخدم معين."""
    result = await api_checker.check_single_username(username)
    
    return UsernameCheckResponse(
        username=result["username"],
        available=result["available"],
        message="متاح" if result["available"] else "غير متاح أو حدث خطأ"
    )

@app.post("/check", response_model=CheckResponse)
async def check_usernames(request: CheckRequest):
    """يبحث عن أسماء مستخدمين متاحة مع وجود نقطة أو شرطة سفلية."""
    try:
        result = await api_checker.find_available_usernames(
            count=request.count,
            length=request.length
        )
        
        return CheckResponse(**result)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"حدث خطأ: {str(e)}")

@app.get("/check")
async def quick_check(count: int = 1, length: int = 5):
    """نسخة سريعة من فحص أسماء المستخدمين (GET) - مع وجود نقطة أو شرطة سفلية."""
    try:
        result = await api_checker.find_available_usernames(
            count=count,
            length=length
        )
        
        return CheckResponse(**result)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"حدث خطأ: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app, 
        host="0.0.0.0",  # يستمع على جميع الواجهات
        port=8000,       # البورت الافتراضي
        log_level="info"
    )