import mongoose from "mongoose";
import { seedAdmin } from "../utils/adminSeeder.js";

export const connection = () => {
  mongoose
    .connect(process.env.MONGO_URI, {
      dbName: "MERN_AUCTION_PLATFORM",
    })
    .then(() => {
      console.log("Connected to database.");
      seedAdmin();
    })
    .catch((err) => {
      console.log(`Some error occured while connecting to database: ${err}`);
    });
};
