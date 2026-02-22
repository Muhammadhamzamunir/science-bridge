import { Request, Response, NextFunction } from "express";
import { IPTechnology } from "../schemas/ipTechnologies";
import { IPFilter } from "../schemas/ipFilters";


export const getIpById = async (req: any, res: Response, next: NextFunction) => {
  try {
    const ipTechnology: any = await IPTechnology.findById(req.params.id).lean();
    if (!ipTechnology) {
      return res.status(404).json({
        success: false,
        message: "IP Retrieval Failed-Unable to retrieve this IP Technology, try again.",
      });
    }

    // Ensure tagging is available at the top-level too
    if (ipTechnology.processing_results?.stage_2?.tagging) {
      ipTechnology.tagging = ipTechnology.processing_results.stage_2.tagging;
    }

    return res.status(200).json({
      success: true,
      message: "",
      ip: ipTechnology,
    });
  } catch (error) {
    next(error);
  }
};



export const getIpTechnologies = async (req: Request, res: Response, next: NextFunction) => {
  try {
    const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
    const rawLimit = Number(req.query.limit);
    const limit = Number.isFinite(rawLimit)
      ? Math.min(Math.max(rawLimit, 1), 500)
      : 100;
    const skip = (page - 1) * limit;

    // Build filter query based on request parameters
    const filterQuery: any = { "processing_results.stage_2.tagging": { $exists: true } };

    const filterKeys = [
      "mainSector",
      "primaryTherapeuticArea",
      "therapeuticModalities",
      "deviceCategories",
      "developmentPhase",
      "methodologies",
      "intellectualProperty",
      "developerType",
      "ipStatus",
      "spinoutStatus",
      "licensingIntent",
      "inventors",
      "countryRegion",
      "date",
    ];

    for (const key of filterKeys) {
      if (req.query[key]) {
        try {
          const filterValues = JSON.parse(req.query[key] as string);
          if (Array.isArray(filterValues) && filterValues.length > 0) {
            if (key === "intellectualProperty") {
              const ipFilters: any = {};
              for (const value of filterValues) {
                if (value.includes(":")) {
                  const [category, item] = value.split(":");
                  if (!ipFilters[category]) ipFilters[category] = [];
                  ipFilters[category].push(item);
                }
              }

              if (Object.keys(ipFilters).length > 0) {
                for (const [category, items] of Object.entries(ipFilters)) {
                  filterQuery[`processing_results.stage_2.tagging.${key}Classification.${category}`] = {
                    $in: items,
                  };
                }
              }
            }
              else if (key === "developerType") {
                // Handle developer type with organization filters
                const developerTypes = filterValues;
                if (!Array.isArray(developerTypes)) return;

                const orConditions: any[] = [];

                for (const value of developerTypes) {
                  if (typeof value === "object" && value.type) {
                    // Organization-specific filter with both type and organization
                    orConditions.push({
                      type: value.type,
                      organization: value.organization
                    });
                  } else if (typeof value === "string") {
                    // String filter - check both type and organization fields with partial matching
                    const valueLower = value.toLowerCase().trim();
                    const regex = new RegExp(valueLower.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i');
                    
                    orConditions.push({
                      $or: [
                        { type: { $regex: regex } },
                        { organization: { $regex: regex } }
                      ]
                    });
                  }
                }

                if (orConditions.length > 0) {
                  filterQuery[`processing_results.stage_2.tagging.${key}`] = {
                    $elemMatch: orConditions.length === 1 ? orConditions[0] : { $or: orConditions }
                  };
                }
            } else if (key === "inventors") {
              const inventorRegexPatterns = filterValues.map((name: string) => {
                const normalizedName = name.trim().replace(/\s+/g, '\\s+');
                return new RegExp(normalizedName, 'i');
              });
              
              filterQuery[`processing_results.stage_2.tagging.${key}`] = {
                $in: inventorRegexPatterns,
              };
             } else if (key === "date") {
               // Handle simple date range format: [startDate, endDate]
               if (filterValues.length === 2 && typeof filterValues[0] === "string" && typeof filterValues[1] === "string") {
                 filterQuery._dateRange = {
                   start: new Date(filterValues[0]),
                   end: new Date(filterValues[1]),
                 };
               }
            } else {
              filterQuery[`processing_results.stage_2.tagging.${key}`] = {
                $in: filterValues,
              };
            }
          }
        } catch (e) {
          console.error(`Error parsing filter for ${key}:`, e);
        }
      }
    }

    // Extract date range if present and remove from filterQuery
    const dateRange = filterQuery._dateRange;
    delete filterQuery._dateRange;

    // Base pipeline
    const pipeline: any[] = [
      { $match: filterQuery },
    ];

    // Add date range filter if present
    if (dateRange) {
      const startStr = new Date(dateRange.start).toISOString().slice(0, 10);
      const endStr = new Date(dateRange.end).toISOString().slice(0, 10);
      pipeline.push({
        $match: {
          "details.normalized_date": {
            $gte: startStr,
            $lte: endStr,
          },
        },
      });
    }

    // Build separate pipelines: sort only for items query
    const itemsPipeline: any[] = [
      ...pipeline,
      { $sort: { "details.normalized_date": -1 } },
      { $skip: skip },
      { $limit: limit },
    ];

    const countPipeline: any[] = [
      ...pipeline,
      { $count: "total" },
    ];

    const [items, totalResult] = await Promise.all([
      IPTechnology.aggregate(itemsPipeline).allowDiskUse(true),
      IPTechnology.aggregate(countPipeline).allowDiskUse(true),
    ]);

    const total = totalResult.length > 0 ? totalResult[0].total : 0;

    // Add top-level tagging for each item
    const transformedItems = items.map((doc: any) => {
      if (doc.processing_results?.stage_2?.tagging) {
        doc.tagging = doc.processing_results.stage_2.tagging;
      }
      return doc;
    });

    return res.status(200).json({
      success: true,
      message: "",
      data: {
        items: transformedItems,
        page,
        limit,
        total,
        totalPages: Math.ceil(total / limit),
        hasNext: skip + items.length < total,
        hasPrev: page > 1,
      },
    });
  } catch (error) {
    next(error);
  }
};

/**
 * Builds a MongoDB filter condition for a specific filter key and values
 * Handles special cases like intellectualProperty, developerType, inventors, date
 */
const buildFilterCondition = (key: string, filterValues: any[]): any => {
  if (key === "intellectualProperty") {
    const ipFilters: any = {};
    for (const value of filterValues) {
      if (value.includes(":")) {
        const [category, item] = value.split(":");
        if (!ipFilters[category]) ipFilters[category] = [];
        ipFilters[category].push(item);
      }
    }

    if (Object.keys(ipFilters).length > 0) {
      const conditions: any[] = [];
      for (const [category, items] of Object.entries(ipFilters)) {
        conditions.push({
          [`processing_results.stage_2.tagging.${key}Classification.${category}`]: {
            $in: items,
          },
        });
      }
      return conditions.length === 1 ? conditions[0] : { $and: conditions };
    }
    return null;
  } else if (key === "developerType") {
    const developerTypes = filterValues;
    if (!Array.isArray(developerTypes)) return null;

    const orConditions: any[] = [];

    for (const value of developerTypes) {
      if (typeof value === "object" && value.type) {
        orConditions.push({
          [`processing_results.stage_2.tagging.${key}`]: {
            $elemMatch: {
              type: value.type,
              organization: value.organization,
            },
          },
        });
      } else if (typeof value === "string") {
        const valueLower = value.toLowerCase().trim();
        const regex = new RegExp(valueLower.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i');
        
        orConditions.push({
          [`processing_results.stage_2.tagging.${key}`]: {
            $elemMatch: {
              $or: [
                { type: { $regex: regex } },
                { organization: { $regex: regex } }
              ]
            }
          },
        });
      }
    }

    if (orConditions.length > 0) {
      return orConditions.length === 1 ? orConditions[0] : { $or: orConditions };
    }
    return null;
  } else if (key === "inventors") {
    const inventorRegexPatterns = filterValues.map((name: string) => {
      const normalizedName = name.trim().replace(/\s+/g, '\\s+');
      return new RegExp(normalizedName, 'i');
    });
    
    return {
      [`processing_results.stage_2.tagging.${key}`]: {
        $in: inventorRegexPatterns,
      },
    };
  } else if (key === "date") {
    if (filterValues.length === 2 && typeof filterValues[0] === "string" && typeof filterValues[1] === "string") {
      return {
        _dateRange: {
          start: new Date(filterValues[0]),
          end: new Date(filterValues[1]),
        },
      };
    }
    return null;
  } else {
    return {
      [`processing_results.stage_2.tagging.${key}`]: {
        $in: filterValues,
      },
    };
  }
};

export const getIpTechnologiesAdvance = async (req: Request, res: Response, next: NextFunction) => {
  try {
    const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
    const rawLimit = Number(req.query.limit);
    const limit = Number.isFinite(rawLimit)
      ? Math.min(Math.max(rawLimit, 1), 500)
      : 100;
    const skip = (page - 1) * limit;

    const baseFilter: any = { "processing_results.stage_2.tagging": { $exists: true } };

    // Parse advanced filters from query parameters
    // Format: each filter key contains JSON: {"values": [...], "operator": "AND"|"OR"|{...}}
    // Example: mainSector={"values":["Life Sciences"],"operator":"OR"}
    const filterKeys = [
      "mainSector",
      "primaryTherapeuticArea",
      "therapeuticModalities",
      "deviceCategories",
      "developmentPhase",
      "methodologies",
      "intellectualProperty",
      "developerType",
      "ipStatus",
      "spinoutStatus",
      "licensingIntent",
      "inventors",
      "countryRegion",
      "date",
    ];

    const advancedFilters: any[] = [];

    for (const key of filterKeys) {
      if (req.query[key]) {
        try {
          const filterData = JSON.parse(req.query[key] as string);
          
          if (filterData && filterData.values && Array.isArray(filterData.values) && filterData.values.length > 0) {
            // Extract operator - handle both string and object formats
            let operator = "AND"; // default
            if (filterData.operator) {
              if (typeof filterData.operator === "string") {
                operator = filterData.operator;
              } else if (typeof filterData.operator === "object") {
                // If operator is an object like {"1":"AND"}, extract the first value
                const operatorValues = Object.values(filterData.operator);
                operator = operatorValues.length > 0 ? String(operatorValues[0]) : "AND";
              }
            }

            advancedFilters.push({
              key,
              operator,
              values: filterData.values,
            });
          }
        } catch (e) {
          console.error(`Error parsing filter for ${key}:`, e);
          // Continue processing other filters even if one fails
        }
      }
    }

    // Build filter conditions with AND/OR operators
    // Structure: Each filter has an operator that determines how it combines with other filters
    // AND: This filter must match (all AND filters must be satisfied)
    // OR: This filter is optional (at least one OR filter must match)
    const andConditions: any[] = [];
    const orConditions: any[] = [];
    let dateRange: any = null;

    for (const filter of advancedFilters) {
      const { key, operator, values } = filter;
      
      if (!key || !operator || !values || !Array.isArray(values) || values.length === 0) {
        continue;
      }

      const condition = buildFilterCondition(key, values);
      
      if (!condition) {
        continue;
      }

      // Handle date range separately
      if (condition._dateRange) {
        dateRange = condition._dateRange;
        continue;
      }

      // Group conditions by operator
      const operatorUpper = operator.toUpperCase();
      
      if (operatorUpper === "AND") {
        // For AND, add the condition as-is (may contain nested $and/$or from buildFilterCondition)
        andConditions.push(condition);
      } else if (operatorUpper === "OR") {
        // For OR, add to OR group
        orConditions.push(condition);
      }
    }

    // Build the final filter query
    let filterQuery: any = { ...baseFilter };
    const finalConditions: any[] = [];

    // All AND conditions must be satisfied
    if (andConditions.length > 0) {
      // Add each AND condition separately - they all must match
      finalConditions.push(...andConditions);
    }

    // Each OR condition must match at least one of its values
    // Add each OR condition separately (they're already structured as OR conditions internally)
    if (orConditions.length > 0) {
      finalConditions.push(...orConditions);
    }

    // Build final query
    if (finalConditions.length === 0) {
      filterQuery = baseFilter;
    } else if (finalConditions.length === 1) {
      // Merge single condition with base filter
      filterQuery = { ...baseFilter, ...finalConditions[0] };
    } else {
      // Multiple conditions - use $and to combine them
      // This ensures: (all AND conditions) AND (at least one OR condition)
      filterQuery = { ...baseFilter, $and: finalConditions };
    }

    // Base pipeline
    const pipeline: any[] = [
      { $match: filterQuery },
    ];

    // Add date range filter if present
    if (dateRange) {
      const startStr = new Date(dateRange.start).toISOString().slice(0, 10);
      const endStr = new Date(dateRange.end).toISOString().slice(0, 10);
      pipeline.push({
        $match: {
          "details.normalized_date": {
            $gte: startStr,
            $lte: endStr,
          },
        },
      });
    }

    // Build separate pipelines: sort only for items query
    const itemsPipeline: any[] = [
      ...pipeline,
      { $sort: { "details.normalized_date": -1 } },
      { $skip: skip },
      { $limit: limit },
    ];

    const countPipeline: any[] = [
      ...pipeline,
      { $count: "total" },
    ];

    const [items, totalResult] = await Promise.all([
      IPTechnology.aggregate(itemsPipeline).allowDiskUse(true),
      IPTechnology.aggregate(countPipeline).allowDiskUse(true),
    ]);

    const total = totalResult.length > 0 ? totalResult[0].total : 0;

    // Add top-level tagging for each item
    const transformedItems = items.map((doc: any) => {
      if (doc.processing_results?.stage_2?.tagging) {
        doc.tagging = doc.processing_results.stage_2.tagging;
      }
      return doc;
    });

    // Return null if no results found
    if (total === 0) {
      return res.status(200).json({
        success: true,
        message: "",
        data: null,
      });
    }

    return res.status(200).json({
      success: true,
      message: "",
      data: {
        items: transformedItems,
        page,
        limit,
        total,
        totalPages: Math.ceil(total / limit),
        hasNext: skip + items.length < total,
        hasPrev: page > 1,
      },
    });
  } catch (error) {
    next(error);
  }
};

let cachedFilters: any[] | null = null;
let lastFetchedAt: number | null = null;
const CACHE_TTL_MS = 10 * 60 * 1000; // 10 minutes cache

export const getIpFilters = async (req: Request, res: Response, next: NextFunction) => {
  try {
    const now = Date.now();

    if (cachedFilters && lastFetchedAt && now - lastFetchedAt < CACHE_TTL_MS) {
      return res.json({
        success: true,
        data: cachedFilters,
        count: cachedFilters.length,
        cached: true,
      });
    }

    const filters = await IPFilter.find({}, { _id: 0, updated_at: 0 }).lean();

    cachedFilters = filters;
    lastFetchedAt = now;

    return res.json({
      success: true,
      data: filters,
      count: filters.length,
      cached: false,
    });
  } catch (error: any) {
    console.error('Error fetching filters:', error);
    return res.status(500).json({
      success: false,
      error: 'Failed to fetch filters',
      message: error.message,
    });
  }
};
