import { Request, Response } from "express";
import { IPTechnology } from "../schemas/ipTechnologies";

/**
 * Performs a fast, debounced search against IP Technologies
 * Returns minimal fields for quick rendering
 */
export const searchIPTechnologies = async (req: Request, res: Response) => {
  try {
    const query = req.query.q?.toString() || '';
    const page = Math.max(parseInt(String(req.query.page ?? 1), 10) || 1, 1);
    const rawLimit = Number(req.query.limit);
    const limit = Number.isFinite(rawLimit)
      ? Math.min(Math.max(rawLimit, 1), 100)
      : 25;
    const skip = (page - 1) * limit;

    if (!query) {
      return res.status(200).json({
        success: true,
        data: { items: [], total: 0, hasMore: false }
      });
    }
    const pipeline = [
      {
        $search: {
          compound: {
            should: [
              { autocomplete: { query, path: "details.title" } },
              { autocomplete: { query, path: "details.organizations.name" } },
              { text: { query, path: "details.abstract" } },
              { autocomplete: { query, path: "university_name" } }
            ]
          }
        }
      },
      { $skip: skip },
      { $limit: limit },
      { $addFields: { score: { $meta: "searchScore" } } }
    ];

    // Get total count for pagination
    const countPipeline = [
      pipeline[0],
      { $count: "total" }
    ];

    const [results, totalResult] = await Promise.all([
      IPTechnology.aggregate(pipeline),
      IPTechnology.aggregate(countPipeline)
    ]);
    const total = totalResult.length > 0 ? totalResult[0].total : 0;
    const totalPages = Math.ceil(total / limit);
    const hasNext = skip + results.length < total;

    const transformedResults = results.map((doc: any) => {
      if (doc.processing_results?.stage_2?.tagging) {
        doc.tagging = doc.processing_results.stage_2.tagging;
      }
      return doc;
    });

    return res.status(200).json({
      success: true,
      data: {
        items: transformedResults,
        page,
        limit,
        total,
        totalPages,
        hasNext
      }
    });
  } catch (error) {
    console.error('IP Search error:', error);
    return res.status(500).json({
      success: false,
      message: 'Failed to perform search',
      error: String(error)
    });
  }
};