import os
from datetime import datetime

import numpy as np
import pandas as pd
from bson import ObjectId
from dotenv import load_dotenv
from pymongo import MongoClient
from sklearn.cluster import KMeans
from sklearn.preprocessing import LabelEncoder, StandardScaler


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _to_str(value):
    """Convert any value (ObjectId, datetime, etc.) to a plain string."""
    if hasattr(value, 'isoformat'):
        return value.isoformat()
    return str(value)


def clean_document(doc):
    """Recursively make a MongoDB document JSON-serialisable."""
    for key, value in doc.items():
        if hasattr(value, 'isoformat'):
            doc[key] = value.isoformat()
        elif isinstance(value, ObjectId):
            doc[key] = str(value)
        elif not isinstance(value, (int, float, bool, str, dict, list, type(None))):
            doc[key] = str(value)
        elif isinstance(value, dict):
            clean_document(value)
        elif isinstance(value, list):
            for i, item in enumerate(value):
                if isinstance(item, dict):
                    clean_document(item)
                elif isinstance(item, ObjectId):
                    value[i] = str(item)
                elif not isinstance(item, (int, float, bool, str, dict, list, type(None))):
                    value[i] = str(item)
    return doc


def _safe_object_id(value):
    """Return a string representation of an ObjectId or plain string."""
    if isinstance(value, ObjectId):
        return str(value)
    return str(value)


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def _load_data(db):
    """Load active auctions and all bids from MongoDB."""
    now = datetime.utcnow()

    # Load ALL active auctions - we do NOT filter by user here.
    # User-level exclusions happen later so the cluster lookup still works.
    active_filter = {
        "startTime": {"$lte": now},
        "endTime":   {"$gt":  now},
    }
    auctions = list(db.auctions.find(active_filter))
    bids     = list(db.bids.find())

    print(f"[Recommender] Active auctions loaded: {len(auctions)}")
    print(f"[Recommender] Bids loaded: {len(bids)}")
    return auctions, bids


# ---------------------------------------------------------------------------
# Feature engineering & clustering
# ---------------------------------------------------------------------------

def _build_auctions_df(auctions, bids):
    """
    Build a cleaned DataFrame of active auctions with engineered features
    and KMeans cluster labels.
    """
    if not auctions:
        return pd.DataFrame()

    # Count bids per auction
    bid_counts = {}
    for bid in bids:
        aid = _safe_object_id(bid.get("auctionItem", ""))
        bid_counts[aid] = bid_counts.get(aid, 0) + 1

    df = pd.DataFrame([clean_document(dict(a)) for a in auctions])

    # --- numeric features ---
    df['num_bids']    = df['_id'].apply(lambda x: bid_counts.get(str(x), 0))
    df['startingBid'] = pd.to_numeric(df.get('startingBid', 0), errors='coerce').fillna(0)
    df['currentBid']  = pd.to_numeric(df.get('currentBid',  0), errors='coerce').fillna(0)

    # --- categorical features ---
    le_cat = LabelEncoder()
    df['category_encoded'] = (
        le_cat.fit_transform(df['category'].astype(str))
        if 'category' in df.columns else 0
    )

    le_cond = LabelEncoder()
    df['condition_encoded'] = (
        le_cond.fit_transform(df['condition'].astype(str))
        if 'condition' in df.columns else 0
    )

    # --- cluster ---
    features = ['num_bids', 'startingBid', 'currentBid',
                'category_encoded', 'condition_encoded']
    X = df[features].fillna(0).values

    n_clusters = min(3, len(df))
    if n_clusters > 1:
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)
        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        df['cluster'] = kmeans.fit_predict(X_scaled)
    else:
        df['cluster'] = 0

    return df


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def recommend_for_user(user_id, top_n=5):
    """
    Return a DataFrame of up to *top_n* recommended active auctions for
    *user_id*.  Returns an empty DataFrame on any unrecoverable error.
    """
    load_dotenv()
    MONGODB_URI  = os.getenv("MONGODB_URI")
    MONGODB_NAME = os.getenv("MONGODB_NAME")
    if not MONGODB_URI or not MONGODB_NAME:
        print("[Recommender] ERROR: Missing MONGODB_URI or MONGODB_NAME env vars.")
        return pd.DataFrame()

    client = MongoClient(MONGODB_URI)
    db     = client[MONGODB_NAME]

    auctions, bids = _load_data(db)
    if not auctions:
        print("[Recommender] No active auctions found — returning empty.")
        return pd.DataFrame()

    # Build full clustered DataFrame (no user filtering yet)
    auctions_df = _build_auctions_df(auctions, bids)
    if auctions_df.empty:
        return pd.DataFrame()

    user_id_str = str(user_id)

    # -----------------------------------------------------------------------
    # Resolve user bid history
    # -----------------------------------------------------------------------
    bids_df = pd.DataFrame([clean_document(dict(b)) for b in bids]) if bids else pd.DataFrame()

    user_bids = pd.DataFrame()
    if not bids_df.empty and 'bidder' in bids_df.columns:
        bids_df['bidder_id'] = bids_df['bidder'].apply(
            lambda x: str(x.get('id', '')) if isinstance(x, dict) else ''
        )
        user_bids = bids_df[bids_df['bidder_id'] == user_id_str].copy()

        if not user_bids.empty and 'createdAt' in user_bids.columns:
            user_bids = user_bids.sort_values('createdAt', ascending=True)

    has_bid_history = not user_bids.empty
    print(f"[Recommender] User has bid history: {has_bid_history}")

    # -----------------------------------------------------------------------
    # Cold-start: no bid history → popular auctions
    # -----------------------------------------------------------------------
    if not has_bid_history:
        # Exclude auctions created by this user (safe ObjectId → string compare)
        candidates = auctions_df[
            auctions_df['createdBy'].apply(_safe_object_id) != user_id_str
        ].copy()

        if candidates.empty:
            candidates = auctions_df.copy()

        result = candidates.sort_values(
            ['num_bids', 'currentBid'], ascending=[False, False]
        ).head(top_n)

        print(f"[Recommender] Cold-start — returning {len(result)} popular items.")
        return _finalise(result)

    # -----------------------------------------------------------------------
    # Warm-start: find cluster from the user's most recent bid
    # -----------------------------------------------------------------------
    last_auction_id = str(user_bids.iloc[-1]['auctionItem'])

    # IMPORTANT: look up the cluster on the FULL auctions_df BEFORE excluding
    # any candidate auctions.  This is the key fix — previously the auction
    # was excluded before this lookup, causing an IndexError every time.
    cluster_rows = auctions_df[auctions_df['_id'] == last_auction_id]

    already_bid_ids  = set(user_bids['auctionItem'].apply(str).unique())
    # Safe string comparison for createdBy (ObjectId stored in Mongo)
    created_by_user  = auctions_df['createdBy'].apply(_safe_object_id) == user_id_str

    # Now build the candidate pool (exclude bid-on + self-created auctions)
    candidates = auctions_df[
        (~auctions_df['_id'].isin(already_bid_ids)) & (~created_by_user)
    ].copy()

    if candidates.empty:
        print("[Recommender] No candidates after filtering — returning empty.")
        return pd.DataFrame()

    # -----------------------------------------------------------------------
    # Cluster-based ranking
    # -----------------------------------------------------------------------
    if not cluster_rows.empty:
        user_cluster = int(cluster_rows.iloc[0]['cluster'])
        print(f"[Recommender] Selected cluster: {user_cluster}")

        same_cluster  = candidates[candidates['cluster'] == user_cluster]
        other_cluster = candidates[candidates['cluster'] != user_cluster]

        # Fill top_n from same cluster first, then from others
        if len(same_cluster) >= top_n:
            result = same_cluster.sort_values(
                ['num_bids', 'currentBid'], ascending=[False, False]
            ).head(top_n)
        else:
            needed = top_n - len(same_cluster)
            filler = other_cluster.sort_values(
                ['num_bids', 'currentBid'], ascending=[False, False]
            ).head(needed)
            result = pd.concat([same_cluster, filler]).drop_duplicates('_id')
    else:
        # last-bid auction is not in the active pool (expired / deleted)
        print("[Recommender] Last-bid auction not in active pool — falling back to popular.")
        result = candidates.sort_values(
            ['num_bids', 'currentBid'], ascending=[False, False]
        ).head(top_n)

    print(f"[Recommender] Final items returned: {len(result)}")
    return _finalise(result)


# ---------------------------------------------------------------------------
# Output shaping
# ---------------------------------------------------------------------------

_FRONTEND_FIELDS = ['_id', 'title', 'category', 'startingBid',
                    'currentBid', 'image', 'endTime', 'bids']


def _finalise(df):
    """Keep only the fields the frontend cards need."""
    keep = [c for c in _FRONTEND_FIELDS if c in df.columns]
    return df[keep].reset_index(drop=True)


if __name__ == "__main__":
    print("🤖 Recommender module ready.")
