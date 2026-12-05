export const STATES = [
  ["01", "Jammu and Kashmir"], ["02", "Himachal Pradesh"], ["03", "Punjab"], ["04", "Chandigarh"],
  ["05", "Uttarakhand"], ["06", "Haryana"], ["07", "Delhi"], ["08", "Rajasthan"], ["09", "Uttar Pradesh"],
  ["10", "Bihar"], ["11", "Sikkim"], ["12", "Arunachal Pradesh"], ["13", "Nagaland"], ["14", "Manipur"],
  ["15", "Mizoram"], ["16", "Tripura"], ["17", "Meghalaya"], ["18", "Assam"], ["19", "West Bengal"],
  ["20", "Jharkhand"], ["21", "Odisha"], ["22", "Chhattisgarh"], ["23", "Madhya Pradesh"], ["24", "Gujarat"],
  ["26", "Dadra and Nagar Haveli and Daman and Diu"], ["27", "Maharashtra"], ["29", "Karnataka"], ["30", "Goa"],
  ["31", "Lakshadweep"], ["32", "Kerala"], ["33", "Tamil Nadu"], ["34", "Puducherry"],
  ["35", "Andaman and Nicobar Islands"], ["36", "Telangana"], ["37", "Andhra Pradesh"], ["38", "Ladakh"],
];

export const stateName = (code) => STATES.find(([c]) => c === code)?.[1] ?? "";

export const UNITS = [
  ["m", "Metre"], ["pcs", "Piece"], ["kg", "Kg"], ["set", "Set"], ["roll", "Roll"], ["yard", "Yard"],
];

export const GST_RATES = [0, 5, 12, 18, 28];

export const PAYMENT_MODES = [
  ["cash", "Cash"], ["upi", "UPI"], ["card", "Card"], ["bank", "Bank transfer"], ["cheque", "Cheque"],
];

export const CATEGORIES = ["Saree", "Cotton fabric", "Silk", "Polyester", "Suiting", "Shirting", "Dhoti", "Readymade", "Other"];

export const GSTIN_PATTERN = "[0-9]{2}[A-Za-z]{5}[0-9]{4}[A-Za-z][1-9A-Za-z][Zz][0-9A-Za-z]";

// Same check-digit rule as backend/app/gstin.py, so typos are caught before saving.
const GST_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ";
export function isValidGstin(value) {
  const g = (value || "").toUpperCase();
  if (!new RegExp(`^${GSTIN_PATTERN}$`, "i").test(g)) return false;
  let total = 0;
  for (let i = 0; i < 14; i++) {
    const p = GST_CHARS.indexOf(g[i]) * (i % 2 ? 2 : 1);
    total += Math.floor(p / 36) + (p % 36);
  }
  return GST_CHARS[(36 - (total % 36)) % 36] === g[14];
}
