# Recommender Service

This service provides personalized auction recommendations for the MERN Auction Platform. It uses live MongoDB data to cluster auctions via KMeans and recommends items based on a user's recent bidding behavior.

## Requirements

- Python 3.9+
- MongoDB Atlas connection details

## Setup

1. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Configure environment variables in `.env`:
   ```env
   MONGODB_URI=mongodb+srv://...
   MONGODB_NAME=MERN_AUCTION_PLATFORM
   ```

## Running the Service

Start the Flask application:
```bash
python flask_app.py
```
The service will start on `http://localhost:5001`.

## Endpoints

### `GET /health`
Returns the status of the service.
**Response:** `{ "status": "ok" }`

### `GET /recommend/<user_id>`
Generates up to 5 recommended auctions for the given user ID. Only returns active, approved auctions that were not created by the user and have not already been bid on by the user.
**Response:**
```json
{
  "success": true,
  "items": [
    {
      "_id": "...",
      "title": "...",
      "startingBid": 100,
      ...
    }
  ]
}
```
