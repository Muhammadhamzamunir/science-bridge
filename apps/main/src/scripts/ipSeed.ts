// src/scripts/seed-ip.ts
import "dotenv/config";
import fs from "fs/promises";
import path from "path";
import mongoose, { Types } from "mongoose";
import { IPTechnology } from "../schemas/ipTechnologies";

function unwrapOid(raw: any): string {
  if (raw && typeof raw === "object" && typeof raw.$oid === "string") return raw.$oid;
  if (typeof raw === "string") return raw;
  throw new Error(`Unsupported _id format: ${JSON.stringify(raw)}`);
}

function normalizeDoc(doc: any) {
  if (doc && typeof doc === "object" && doc._id) {
    doc._id = unwrapOid(doc._id);
  }
  return doc;
}

async function loadJson(filePath: string) {
  const raw = await fs.readFile(filePath, "utf8");
  try {
    return JSON.parse(raw);
  } catch (e: any) {
    throw new Error(`Failed to parse JSON at ${filePath}: ${e.message}`);
  }
}

async function upsertItems(items: any[]) {
  let upserts = 0, updates = 0, skipped = 0;

  for (const raw of items) {
    const doc = normalizeDoc(raw);
    const hasId = !!doc?._id;
    const hasUrl = !!doc?.url;

    if (!hasId && !hasUrl) {
      skipped++;
      continue;
    }
    const filter = hasId
      ? { _id: new Types.ObjectId(doc._id) }
      : { url: doc.url };
    const { _id, ...rest } = doc;
    const update: any = { $set: rest };
    if (hasId) {
      update.$setOnInsert = { _id: new Types.ObjectId(_id) };
    }

    const res = await IPTechnology.updateOne(
      filter,
      update,
      { upsert: true, runValidators: true, setDefaultsOnInsert: true }
    );
    const r: any = res as any;
    if (r.upsertedCount || r.upserted) upserts++;
    else if (r.modifiedCount) updates++;
  }

  return { upserts, updates, skipped };
}

async function seedPath(inputPath: string) {
  const stat = await fs.stat(inputPath);
  const files = stat.isDirectory()
    ? (await fs.readdir(inputPath))
        .filter(f => f.toLowerCase().endsWith(".json"))
        .map(f => path.join(inputPath, f))
    : [inputPath];

  let totals = { upserts: 0, updates: 0, skipped: 0 };

  for (const file of files) {
    console.log(`📄 Seeding ${file}`);
    const parsed = await loadJson(file);
    const items = Array.isArray(parsed) ? parsed : [parsed];
    const r = await upsertItems(items);
    totals.upserts += r.upserts;
    totals.updates += r.updates;
    totals.skipped += r.skipped;
  }

  console.log(
    `✅ Done. Upserted: ${totals.upserts}, Updated: ${totals.updates}, Skipped: ${totals.skipped}`
  );
}

async function main() {
  const mongoUri = process.env.MONGODB_URI  || "";
  console.log(mongoUri, "mongoooURO");
  
  const argPath =
    process.argv[2] ||
    process.env.SEED_FILE ||
    path.resolve(process.cwd(), "src/data/ip.json");

  console.log(`Connecting to MongoDB: ${mongoUri}`);
  await mongoose.connect(mongoUri);
  await IPTechnology.init();

  await seedPath(path.resolve(process.cwd(), argPath));
}

main()
  .then(() => mongoose.disconnect())
  .catch(async (err) => {
    console.error("❌ Seed error:", err);
    try { await mongoose.disconnect(); } catch {}
    process.exit(1);
  });
