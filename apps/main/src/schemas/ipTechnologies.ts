import { Schema, Document, model } from "mongoose";

export interface ILicensingContact {
  name: string;
  phone?: string;
  email?: string;
}

export interface IOrganization {
  logo_url?: string;
  name: string;
}

export interface ICompanyInterest {
  name: string;
  logo_url?: string;
  match_score?: number;
}

export interface IDetails {
  title: string,
  post_date?: string;
  summary?: string[];
  abstract?: string;
  benefit?: string;
  market_application?: string;
  publications?: {
    text?: string;
    urls?: string[];
  };
  image_urls?: string[];
  licensing_contacts?: ILicensingContact[];
  researchers?: string[];
  organizations?: IOrganization[];
  companies_interested?: ICompanyInterest[];
}

/** Root doc */
export interface IIPTechnology extends Document {
  url: string;
  university_name: string;
  image_url?: string;
  is_completed: boolean;
  details: IDetails;
}

const LicensingContactSchema = new Schema<ILicensingContact>(
  {
    name: { type: String, required: true, trim: true },
    phone: { type: String, trim: true },
    email: {
      type: String,
      trim: true,
      validate: {
        validator: (v: string) => !v || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v),
        message: "Invalid email format",
      },
    },
  },
  { _id: false }
);

const OrganizationSchema = new Schema<IOrganization>(
  {
    logo_url: { type: String, trim: true },
    name: { type: String, required: true, trim: true },
  },
  { _id: false }
);

const CompanyInterestSchema = new Schema<ICompanyInterest>(
  {
    name: { type: String, required: true, trim: true },
    logo_url: { type: String, trim: true },
    match_score: {
      type: Number,
      // Coerce "11" => 11, leave numbers as-is
      set: (v: any) => (typeof v === "string" ? parseFloat(v) : v),
    },
  },
  { _id: false }
);

const DetailsSchema = new Schema<IDetails>(
  {
    title: { type: String, trim: true, index: true },
    post_date: { type: String, trim: true },
    summary: { type: [String], default: [] },
    abstract: { type: String },
    benefit: { type: String },
    market_application: { type: String },
    publications: {
      text: { type: String, trim: true },
      urls: { type: [String], default: [] },
    },
    image_urls: { type: [String], default: [] },
    licensing_contacts: { type: [LicensingContactSchema], default: [] },
    researchers: { type: [String], default: [] },
    organizations: { type: [OrganizationSchema], default: [] },
    companies_interested: { type: [CompanyInterestSchema], default: [] },
  },
  { _id: false }
);
const IPTechnologySchema = new Schema<IIPTechnology>(
  {
    url: { type: String, required: true, trim: true, },
    university_name: { type: String, required: true, trim: true, index: true },
    image_url: { type: String, trim: true },
    is_completed: { type: Boolean, default: false, index: true },
    details: { type: DetailsSchema, required: true },
  },
  { timestamps: true,collection: "ip_technologies_v2",strict: false }
);

// Helpful text index for searching
IPTechnologySchema.index({
  "details.title": "text",
  university_name: "text",
});

// Index to support sorting/filtering by normalized date without in-memory sort
IPTechnologySchema.index({ "details.normalized_date": -1 });

export const IPTechnology = model<IIPTechnology>(
  "IP_Technology_v2",
  IPTechnologySchema
);
