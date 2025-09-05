import asyncio
import random
import time
import threading
from datetime import datetime
from typing import Dict, Optional, List
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
import logging
import requests
from threading import Lock
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import uvicorn

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Razorpay UPI Payment API",
    description="API for processing UPI payments through Razorpay",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration
PROXY_URL = "http://brd-customer-hl_1e8f1e4e-zone-datacenter_proxy1:pn64dx0fl8et@brd.superproxy.io:33335"
PROXY = {
    "http": PROXY_URL,
    "https": PROXY_URL,
}

# Razorpay settings
RAZORPAY_AMOUNT = 600000
RAZORPAY_KEY = "rzp_live_YH8KKFKDf540MX"

# Global lock for thread safety
session_lock = Lock()

# Pydantic models for request/response
class UPIRequest(BaseModel):
    upi_id: str = Field(..., description="UPI ID to send payment request to")
    amount: Optional[int] = Field(600000, description="Amount in paise (default: 600000)")
    description: Optional[str] = Field("Delivering Happiness", description="Payment description")

class UPIResponse(BaseModel):
    success: bool
    message: str
    order_id: Optional[str] = None
    session_token: Optional[str] = None

class BatchUPIRequest(BaseModel):
    upi_ids: List[str] = Field(..., description="List of UPI IDs to send payment requests to")
    amount: Optional[int] = Field(600000, description="Amount in paise (default: 600000)")
    description: Optional[str] = Field("Delivering Happiness", description="Payment description")
    max_workers: Optional[int] = Field(5, description="Maximum number of concurrent workers")

class BatchUPIResponse(BaseModel):
    total_requests: int
    successful_requests: int
    failed_requests: int
    results: List[Dict[str, any]]

class OrderRequest(BaseModel):
    amount: int = Field(..., description="Amount in paise")
    quantity: int = Field(..., description="Quantity")
    name: Optional[str] = Field(None, description="Customer name (auto-generated if not provided)")
    phone: Optional[str] = Field(None, description="Customer phone (auto-generated if not provided)")
    email: Optional[str] = Field(None, description="Customer email (auto-generated if not provided)")

class OrderResponse(BaseModel):
    success: bool
    order_id: str
    message: str

# Utility functions
def generate_random_email():
    """Generate a random email address"""
    domains = ['gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com']
    return f"user{int(time.time())}{random.randint(1000, 9999)}@{random.choice(domains)}"

def generate_random_phone():
    """Generate a random Indian phone number"""
    return f"+91{random.randint(7000000000, 9999999999)}"

def generate_random_address():
    """Generate a random address"""
    streets = ['Main St', 'High St', 'Broadway', 'Elm St', 'Oak St', 'Maple Ave', 'Cedar Rd', 'Pine Ln', 'Birch Blvd', 'Willow Way', 'Spruce Dr', 'Ash Ct', 'Cherry Pl', 'Hickory Ter', 'Walnut St', 'Sycamore Ave', 'Magnolia Blvd', 'Cypress Rd', 'Redwood Ln', 'Fir St', 'Juniper Way', 'Linden Ave', 'Chestnut St', 'Dogwood Dr', 'Hemlock Ct', 'Yew Pl', 'Alder Ter', 'Aspen Blvd', 'Cottonwood Rd', 'Eucalyptus Ln', 'Sequoia St', 'Palm Ave', 'Coconut Blvd', 'Olive Rd', 'Fig Ln', 'Pomegranate St', 'Peach Ave', 'Plum Blvd', 'Apricot Rd', 'Nectarine Ln', 'Tangerine St', 'Lemon Ave', 'Lime Blvd', 'Grapefruit Rd', 'Orange Ln']
    cities = ['Delhi', 'Mumbai', 'Bangalore', 'Chennai', 'Kolkata', 'Hyderabad', 'Ahmedabad', 'Pune', 'Jaipur', 'Surat', 'Lucknow', 'Kanpur', 'Nagpur', 'Indore', 'Thane', 'Bhopal', 'Visakhapatnam', 'Patna', 'Vadodara', 'Ghaziabad', 'Ludhiana', 'Agra', 'Nashik', 'Faridabad', 'Meerut', 'Rajkot', 'Kalyan', 'Vasai', 'Varanasi', 'Srinagar', 'Aurangabad', 'Dhanbad', 'Amritsar', 'Navi Mumbai', 'Allahabad', 'Ranchi', 'Howrah', 'Coimbatore', 'Jabalpur', 'Gwalior', 'Vijayawada', 'Jodhpur', 'Madurai', 'Raipur', 'Kota', 'Chandigarh', 'Solapur', 'Bareilly', 'Moradabad', 'Mysore', 'Gurgaon', 'Aligarh', 'Jalandhar', 'Thiruvananthapuram', 'Bhubaneswar', 'Salem', 'Warangal', 'Tiruchirappalli', 'Bikaner', 'Saharanpur', 'Guntur', 'Amravati', 'Jammu', 'Raebareli', 'Udaipur', 'Ajmer', 'Jamshedpur', 'Bhilai', 'Cuttack', 'Firozabad', 'Kochi', 'Dehradun', 'Durgapur', 'Asansol', 'Nanded', 'Kolhapur', 'Siliguri', 'Jhansi', 'Ulhasnagar', 'Jammu', 'Sangli', 'Bikaner']
    return f"{random.randint(1, 999)} {random.choice(streets)}, {random.choice(cities)}, India"

def generate_random_pincode():
    """Generate a random Indian pincode"""
    return str(random.randint(100000, 999999))

def generate_random_name():
    """Generate a random name"""
    first_names = ['Aarav', 'Vivaan', 'Aditya', 'Vihaan', 'Arjun', 'Sai', 'Reyansh', 'Krishna', 'Lakshya', 'Rudra', 'Ayaan', 'Anaya', 'Diya', 'Saanvi', 'Ishita', 'Aarohi', 'Navya', 'Kiara', 'Myra', 'Riya', 'Tanishka', 'Sneha', 'Pooja', 'Naina', 'Ritika', 'Tanvi', 'Aditi', 'Priya', 'Neha', 'Shreya', 'Kavya', 'Anjali', 'Sakshi', 'Meera', 'Isha', 'Radhika', 'Vaishnavi', 'Lavanya', 'Maya', 'Simran', 'Niharika', 'Pallavi', 'Shalini', 'Swara', 'Tanisha', 'Aishwarya', 'Kajal', 'Rupal', 'Sonal', 'Tanya', 'Vani', 'Yashika', 'Zoya']
    last_names = ['Sharma', 'Patel', 'Singh', 'Gupta', 'Kumar', 'Mehta', 'Desai', 'Joshi', 'Reddy', 'Nair', 'Choudhary', 'Verma', 'Yadav', 'Jain', 'Malik', 'Kapoor', 'Saxena', 'Bansal', 'Agarwal', 'Chopra', 'Kaur', 'Rana', 'Thakur', 'Rajput', 'Shetty', 'Menon', 'Iyer', 'Nambiar', 'Pillai', 'Kurup', 'Kamat', 'Naik', 'Dutta', 'Sen', 'Banerjee', 'Mukherjee', 'Ghosh', 'Chatterjee', 'Roy', 'Dasgupta', 'Sinha', 'Bhattacharya', 'Chakraborty', 'Dey', 'Mitra', 'Bose', 'Ganguly', 'Banerji', 'Choudhury', 'Mukhopadhyay', 'Pal', 'Sarkar', 'Mondal', 'Das', 'Roychowdhury']
    return f"{random.choice(first_names)} {random.choice(last_names)}"

# API Functions with better error handling
def get_session_token() -> str:
    """Get session token from Razorpay"""
    url = "https://api.razorpay.com/v1/checkout/public"
    params = {
        "traffic_env": "production",
        "build": "08cd269e430aaad5a44fca95db8f36fdb15debde",
        "build_v1": "0d3ee762e1ca33920f5fc9d25acb6bafcd9c5410",
        "checkout_v2": "1",
        "new_session": "1",
        "keyless_header": "api_v1%3AQ9zqyw6Lg361PTPelAvtP1avGupJbXWxfvviZ%2Bkp2iY5nUbd%2BCyf22gIAMHLlbi%2B8zyfuMaCq%2BjPMENbLsUUhuNjryh57Q%3D%3D",
        "session_token": "dddd"
    }
    
    try:
        response = requests.get(url, params=params, proxies=PROXY, timeout=15)
        if response.status_code == 200:
            data = response.text
            start = data.find('window.session_token="') + len('window.session_token="')
            end = data.find('"', start)
            if start > 21 and end > start:  # Valid indices
                return data[start:end]
    except Exception as e:
        logger.error(f"Error getting session token: {e}")
    
    raise ValueError("Failed to get session token")

def get_order_id(session_token: str, amount: int = 600000, quantity: int = 48, 
                 name: str = None, phone: str = None, email: str = None) -> str:
    """Get order ID from Razorpay"""
    url = "https://api.razorpay.com/v1/payment_pages/pl_F6898ebBY6yeOZ/order"
    headers = {
        'Accept': 'application/json, text/plain, */*',
        'Accept-Language': 'en-US,en;q=0.9',
        'Connection': 'keep-alive',
        'Content-Type': 'application/json',
        'Origin': 'https://pages.razorpay.com',
        'Referer': 'https://pages.razorpay.com/',
        'Sec-Fetch-Dest': 'empty',
        'Sec-Fetch-Mode': 'cors',
        'Sec-Fetch-Site': 'same-site',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36',
        'sec-ch-ua': '"Google Chrome";v="137", "Chromium";v="137", "Not/A)Brand";v="24"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Windows"',
    }
    
    # Use provided values or generate random ones
    customer_name = name or generate_random_name()
    customer_phone = phone or generate_random_phone()
    customer_email = email or generate_random_email()
    
    json_data = {
        "line_items": [
            {
                "payment_page_item_id": "ppi_F6898jjwl0Py5v",
                "amount": amount,
                "quantity": quantity,
            },
        ],
        "notes": {
            "name": customer_name,
            "phone": customer_phone,
            "email": customer_email,
            "seva_for_5_fridays": "No",
        },
    }
    
    try:
        response = requests.post(url, headers=headers, json=json_data, proxies=PROXY, timeout=15)
        if response.status_code == 200:
            data = response.json()
            return data['order']['id']
        logger.error(f"Order creation failed: {response.text}")
    except Exception as e:
        logger.error(f"Error getting order ID: {e}")
    
    raise ValueError("Failed to get order ID")

def send_single_upi_request(upi_id: str, session_token: str, order_id: str, 
                           amount: int = 600000, description: str = "Delivering Happiness") -> bool:
    """Send a single UPI request"""
    url = "https://api.razorpay.com/v1/standard_checkout/payments/create/ajax"
    params = {
        'x_entity_id': order_id,
        'session_token': session_token
    }
    payload = {
        'description': description,
        'notes[transactionId]': f"c16f2eca764a6f5e80a8{random.randint(1000, 9999)}",
        'contact': generate_random_phone(),
        'email': generate_random_email(),
        'currency': "INR",
        'amount': amount,
        'order_id': order_id,
        'method': "upi",
        'vpa': upi_id,
        'upi[flow]': "collect"
    }
    headers = {
        'User-Agent': "Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36",
        'Accept-Encoding': "gzip, deflate, br, zstd",
        'x-session-token': session_token,
        'Origin': "https://api.razorpay.com",
        'Referer': f"https://api.razorpay.com/v1/checkout/public?session_token={session_token}",
        'Accept-Language': "en-IN,en-GB;q=0.9,en-US;q=0.8,en;q=0.7,hi;q=0.6"
    }
    
    try:
        response = requests.post(
            url,
            params=params,
            data=payload,
            headers=headers,
            proxies=PROXY,
            timeout=10
        )
        logger.debug(f"UPI request response: {response.text}")
        return response.status_code == 200
    except Exception as e:
        logger.debug(f"UPI request failed: {e}")
        return False

# API Endpoints
@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "message": "Razorpay UPI Payment API",
        "version": "1.0.0",
        "endpoints": {
            "create_order": "POST /order",
            "send_upi_request": "POST /upi/send",
            "send_batch_upi_requests": "POST /upi/batch",
            "health": "GET /health"
        }
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

@app.post("/order", response_model=OrderResponse)
async def create_order(request: OrderRequest):
    """Create a new Razorpay order"""
    try:
        with session_lock:
            session_token = get_session_token()
            order_id = get_order_id(
                session_token=session_token,
                amount=request.amount,
                quantity=request.quantity,
                name=request.name,
                phone=request.phone,
                email=request.email
            )
        
        return OrderResponse(
            success=True,
            order_id=order_id,
            message="Order created successfully"
        )
    except Exception as e:
        logger.error(f"Order creation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create order: {str(e)}")

@app.post("/upi/send", response_model=UPIResponse)
async def send_upi_request(request: UPIRequest):
    """Send a single UPI payment request"""
    try:
        with session_lock:
            session_token = get_session_token()
            order_id = get_order_id(session_token=session_token, amount=request.amount)
        
        success = send_single_upi_request(
            upi_id=request.upi_id,
            session_token=session_token,
            order_id=order_id,
            amount=request.amount,
            description=request.description
        )
        
        if success:
            return UPIResponse(
                success=True,
                message="UPI request sent successfully",
                order_id=order_id,
                session_token=session_token
            )
        else:
            return UPIResponse(
                success=False,
                message="Failed to send UPI request"
            )
    except Exception as e:
        logger.error(f"UPI request failed: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to send UPI request: {str(e)}")

@app.post("/upi/batch", response_model=BatchUPIResponse)
async def send_batch_upi_requests(request: BatchUPIRequest):
    """Send multiple UPI payment requests concurrently"""
    try:
        with session_lock:
            session_token = get_session_token()
            order_id = get_order_id(session_token=session_token, amount=request.amount)
        
        results = []
        successful_requests = 0
        failed_requests = 0
        
        def process_upi_request(upi_id: str):
            try:
                success = send_single_upi_request(
                    upi_id=upi_id,
                    session_token=session_token,
                    order_id=order_id,
                    amount=request.amount,
                    description=request.description
                )
                return {
                    "upi_id": upi_id,
                    "success": success,
                    "message": "Request sent successfully" if success else "Request failed"
                }
            except Exception as e:
                return {
                    "upi_id": upi_id,
                    "success": False,
                    "message": f"Error: {str(e)}"
                }
        
        # Process requests concurrently
        with ThreadPoolExecutor(max_workers=request.max_workers) as executor:
            future_to_upi = {
                executor.submit(process_upi_request, upi_id): upi_id 
                for upi_id in request.upi_ids
            }
            
            for future in as_completed(future_to_upi):
                result = future.result()
                results.append(result)
                if result["success"]:
                    successful_requests += 1
                else:
                    failed_requests += 1
        
        return BatchUPIResponse(
            total_requests=len(request.upi_ids),
            successful_requests=successful_requests,
            failed_requests=failed_requests,
            results=results
        )
    except Exception as e:
        logger.error(f"Batch UPI request failed: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to process batch UPI requests: {str(e)}")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)