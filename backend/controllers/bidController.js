import { catchAsyncErrors } from "../middlewares/catchAsyncErrors.js";
import ErrorHandler from "../middlewares/error.js";
import { Auction } from "../models/auctionSchema.js";
import { Bid } from "../models/bidSchema.js";
import { User } from "../models/userSchema.js";

/** Auction is live (started, not ended). Matches checkAuctionEndTime window. */
function isAuctionLive(auction, now) {
  const end = new Date(auction.endTime);
  const start = new Date(auction.startTime);
  return start <= now && end > now;
}

/** Distinct live auctions this user has already bid on (may be multiple only in legacy data). */
async function getLiveAuctionsFromUserBids(userId) {
  const now = new Date();
  const userBids = await Bid.find({ "bidder.id": userId }).populate(
    "auctionItem",
    "endTime startTime title"
  );
  const seen = new Set();
  const out = [];
  for (const b of userBids) {
    const other = b.auctionItem;
    if (!other || !isAuctionLive(other, now)) continue;
    const sid = other._id.toString();
    if (seen.has(sid)) continue;
    seen.add(sid);
    out.push(other);
  }
  return out;
}

async function hasOtherLiveBid(userId, currentAuctionId) {
  const live = await getLiveAuctionsFromUserBids(userId);
  const others = live.filter((a) => a._id.toString() !== currentAuctionId.toString());
  return others.length >= 5;
}

/** Returns how many distinct live auctions the bidder is currently active in (max = 5). */
export const getMyActiveBidAuction = catchAsyncErrors(async (req, res) => {
  const live = await getLiveAuctionsFromUserBids(req.user._id);
  const activeAuctionIds = live.map((a) => a._id.toString());
  res.status(200).json({
    success: true,
    liveCount: activeAuctionIds.length,
    atLimit: activeAuctionIds.length >= 5,
    activeAuctionIds,
  });
});

export const placeBid = catchAsyncErrors(async (req, res, next) => {
  const { id } = req.params;
  const auctionItem = await Auction.findById(id);
  if (!auctionItem) {
    return next(new ErrorHandler("Auction Item not found.", 404));
  }
  const { amount } = req.body;
  if (!amount) {
    return next(new ErrorHandler("Please place your bid.", 404));
  }
  if (amount <= auctionItem.currentBid) {
    return next(
      new ErrorHandler("Bid amount must be greater than the current bid.", 404)
    );
  }
  if (amount < auctionItem.startingBid) {
    return next(
      new ErrorHandler("Bid amount must be greater than starting bid.", 404)
    );
  }

  if (await hasOtherLiveBid(req.user._id, auctionItem._id.toString())) {
    return next(
      new ErrorHandler(
        "You already have active bids on 5 live auctions. Wait for one to end before bidding elsewhere.",
        400
      )
    );
  }

  try {
    const existingBid = await Bid.findOne({
      "bidder.id": req.user._id,
      auctionItem: auctionItem._id,
    });
    const existingBidInAuction = auctionItem.bids.find(
      (bid) => bid.userId.toString() == req.user._id.toString()
    );
    if (existingBid && existingBidInAuction) {
      existingBidInAuction.amount = amount;
      existingBid.amount = amount;
      await existingBidInAuction.save();
      await existingBid.save();
      auctionItem.currentBid = amount;
    } else {
      const bidderDetail = await User.findById(req.user._id);
      const bid = await Bid.create({
        amount,
        bidder: {
          id: bidderDetail._id,
          userName: bidderDetail.userName,
          profileImage: bidderDetail.profileImage?.url,
        },
        auctionItem: auctionItem._id,
      });
      auctionItem.bids.push({
        userId: req.user._id,
        userName: bidderDetail.userName,
        profileImage: bidderDetail.profileImage?.url,
        amount,
      });
      auctionItem.currentBid = amount;
    }
    await auctionItem.save();

    res.status(201).json({
      success: true,
      message: "Bid placed.",
      currentBid: auctionItem.currentBid,
    });
  } catch (error) {
    return next(new ErrorHandler(error.message || "Failed to place bid.", 500));
  }
});
