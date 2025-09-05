# Razorpay UPI Payment API

A REST API for processing UPI payments through Razorpay using FastAPI.

## Features

- Create Razorpay orders
- Send single UPI payment requests
- Send batch UPI payment requests with concurrent processing
- Comprehensive error handling and validation
- Auto-generated customer data (names, emails, phone numbers)
- Thread-safe operations

## Installation

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Run the API:
```bash
python main.py
```

The API will be available at `http://localhost:8000`

## API Documentation

Once the server is running, visit:
- Interactive API docs: `http://localhost:8000/docs`
- ReDoc documentation: `http://localhost:8000/redoc`

## Endpoints

### 1. Health Check
- **GET** `/health`
- Returns API health status

### 2. Create Order
- **POST** `/order`
- Creates a new Razorpay order
- Request body:
```json
{
  "amount": 600000,
  "quantity": 48,
  "name": "John Doe",  // Optional
  "phone": "+919876543210",  // Optional
  "email": "john@example.com"  // Optional
}
```

### 3. Send Single UPI Request
- **POST** `/upi/send`
- Sends a UPI payment request to a single UPI ID
- Request body:
```json
{
  "upi_id": "user@paytm",
  "amount": 600000,  // Optional, defaults to 600000
  "description": "Delivering Happiness"  // Optional
}
```

### 4. Send Batch UPI Requests
- **POST** `/upi/batch`
- Sends UPI payment requests to multiple UPI IDs concurrently
- Request body:
```json
{
  "upi_ids": ["user1@paytm", "user2@phonepe", "user3@googlepay"],
  "amount": 600000,  // Optional, defaults to 600000
  "description": "Delivering Happiness",  // Optional
  "max_workers": 5  // Optional, defaults to 5
}
```

## Configuration

The API uses the following configuration (modify in `main.py`):

- **Proxy URL**: For routing requests through a proxy
- **Razorpay Amount**: Default amount in paise (600000 = ₹6000)
- **Razorpay Key**: Your Razorpay API key

## Error Handling

The API includes comprehensive error handling:
- HTTP 500 errors for server-side issues
- Detailed error messages in responses
- Logging for debugging purposes

## Example Usage

### Using curl:

1. **Create an order:**
```bash
curl -X POST "http://localhost:8000/order" \
  -H "Content-Type: application/json" \
  -d '{"amount": 600000, "quantity": 48}'
```

2. **Send UPI request:**
```bash
curl -X POST "http://localhost:8000/upi/send" \
  -H "Content-Type: application/json" \
  -d '{"upi_id": "user@paytm", "amount": 600000}'
```

3. **Send batch UPI requests:**
```bash
curl -X POST "http://localhost:8000/upi/batch" \
  -H "Content-Type: application/json" \
  -d '{"upi_ids": ["user1@paytm", "user2@phonepe"], "amount": 600000}'
```

### Using Python requests:

```python
import requests

# Create order
order_response = requests.post("http://localhost:8000/order", json={
    "amount": 600000,
    "quantity": 48
})

# Send UPI request
upi_response = requests.post("http://localhost:8000/upi/send", json={
    "upi_id": "user@paytm",
    "amount": 600000
})

# Send batch requests
batch_response = requests.post("http://localhost:8000/upi/batch", json={
    "upi_ids": ["user1@paytm", "user2@phonepe", "user3@googlepay"],
    "amount": 600000,
    "max_workers": 3
})
```

## Notes

- All amounts are in paise (1 rupee = 100 paise)
- Customer data (name, phone, email) is auto-generated if not provided
- The API uses thread-safe operations for concurrent processing
- Proxy configuration is included for routing requests
- All requests are logged for debugging purposes