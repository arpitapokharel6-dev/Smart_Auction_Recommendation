import { User } from "../models/userSchema.js";

export const seedAdmin = async () => {
  try {
    const adminEmail = "pkrla55@gmail.com";
    const existingAdmin = await User.findOne({ email: adminEmail });

    if (existingAdmin) {
      console.log("Default admin already exists.");
      return;
    }

    await User.create({
      userName: "Pkrl A",
      email: adminEmail,
      password: "pkrl@123",
      phone: "9800000000",
      address: "Kathmandu, Nepal",
      role: "Super Admin",
      profileImage: {
        public_id: "default_admin_id",
        url: "https://res.cloudinary.com/di9hdo5oa/image/upload/v1700000000/default_admin.png",
      },
      paymentMethods: {
        bankTransfer: {
          bankAccountNumber: "0000000000",
          bankAccountName: "Aarati Admin",
          bankName: "Default Bank",
        },
        paypal: {
          paypalEmail: "aarati@gmail.com",
        },
      },
    });

    console.log("✅ Default Admin created successfully.");
  } catch (error) {
    console.error("❌ Error seeding default admin:", error.message);
  }
};
