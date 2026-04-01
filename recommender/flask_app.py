import os
from flask import Flask, jsonify
from flask_cors import CORS
from dotenv import load_dotenv
from recommender import recommend_for_user

load_dotenv()
app = Flask(__name__)
CORS(app)

@app.route('/health')
def health():
    return jsonify({"status": "ok"})

@app.route('/recommend/<user_id>')
def recommend(user_id):
    try:
        print(f"🔍 Generating recommendations for user: {user_id}")
        recs = recommend_for_user(user_id, top_n=5)
        
        if recs.empty:
            return jsonify({"success": True, "items": []})
            
        items = recs.to_dict(orient='records')
        return jsonify({"success": True, "items": items})
    except Exception as e:
        print(f"❌ Error during recommendation: {str(e)}")
        return jsonify({"success": False, "error": str(e), "items": []}), 500

if __name__ == "__main__":
    print("🚀 Recommender Server starting on http://localhost:5001")
    app.run(port=5001, debug=True)
