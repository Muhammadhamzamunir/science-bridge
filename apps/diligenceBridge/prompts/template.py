# -----------------------------------------------------------------------------
PROMPT_TEMPLATE = """
You must produce a single artifact:

ARTIFACT — MACHINE-READABLE JSON REPORT
- After the memo, output ONE fenced JSON block (```json … ```).
- It MUST match the template keys and structure exactly (see “Strict JSON Template”).
- For each section, output a single string (not an object or array). Use \\n (double backslash-n) to indicate newlines within the string.

Context (optional, verbatim if provided):
{ASSET_CONTEXT}

Step-by-Step Workflow
1) Core Asset Information
   • Extract title, tech ID, abstract, full description, applications, features/benefits, patent status, contact/inventor names, keywords, categories.
   • Summarize novelty and differentiators in your own words.
2) Mechanism of Action (MoA) & Scientific Rationale
   • If targets/proteins are mentioned (e.g., CD147/Basigin), locate peer-reviewed articles or preprints describing MoA, therapeutic effects, preclinical results.
   • Extract efficacy/safety evidence from animal or cell-based studies with precise line/figure pointers.
3) Unmet Need & Indications
   • Using NIH/CDC/WHO/major reviews, report prevalence, incidence, demographics, QoL impact, healthcare costs.
   • Note current treatment limitations and why new therapy is needed.
4) Market Potential
   • Provide current market value (prefer 2024/2025) and projections (e.g., to 2029/2034), with CAGR.
   • Include ≥1 citation for the dollar value AND ≥1 for the CAGR; list growth drivers briefly.
5) Competitive Landscape
   • List existing drug classes/therapies and major companies; include recent approvals/late-stage candidates.
   • Explain how this asset differs (MoA, safety, dosing, route, etc.).
6) Intellectual Property
   • State IP status (pending/granted/licensed) from authoritative sources/tech-transfer listing.
   • Include patent numbers, claims scope (if available), prosecution stage, and any advantages of early-stage IP.
7) Evidence & Development Stage
    • Summarize models, endpoints, key findings, limitations; outline next steps (e.g., humanization, GLP tox, CMC, Phase 1).
8) Commercial Attractiveness Score (CAS)
    • Use a straightforward rubric: for each category below, assign an integer score (0–5) and provide a 1–2 sentence rationale.
       Categories to score:
          - Scientific merit (weight 20%)
          - Market potential (weight 25%)
          - IP strength (weight 15%)
          - Development readiness (weight 10%)
          - Partner fit (weight 10%)
          - Strategic differentiation (weight 20%)
    • Calculate a Weighted Score for each category as (Score 0–5) * (Weight percentage). Sum the weighted scores to compute a Total CAS (0–100 scale). Show the Weighted Score column in the table and include a final Total row.
    • Output the CAS section value as a single Markdown string that contains an HTML table with visible borders for the table and every cell (use inline styles). This ensures the frontend renders a bordered table. The entire HTML table markup should be returned as the section's string value.
    • Example (return exactly the HTML table string as the section value; you may replace example numbers/text with your computed values):

      <table style="border-collapse: collapse; border: 1px solid #000;">
         <thead>
            <tr>
               <th style="border:1px solid #000;padding:6px">Category</th>
               <th style="border:1px solid #000;padding:6px">Score (0-5)</th>
               <th style="border:1px solid #000;padding:6px">Weighted Score</th>
               <th style="border:1px solid #000;padding:6px">Summary</th>
            </tr>
         </thead>
         <tbody>
            <tr>
               <td style="border:1px solid #000;padding:6px">Scientific merit</td>
               <td style="border:1px solid #000;padding:6px">4</td>
               <td style="border:1px solid #000;padding:6px">16</td>
               <td style="border:1px solid #000;padding:6px">Strong preclinical evidence and peer-reviewed support.</td>
            </tr>
            <tr>
               <td style="border:1px solid #000;padding:6px">Market potential</td>
               <td style="border:1px solid #000;padding:6px">5</td>
               <td style="border:1px solid #000;padding:6px">25</td>
               <td style="border:1px solid #000;padding:6px">Large addressable market with growing CAGR.</td>
            </tr>
            <tr>
               <td style="border:1px solid #000;padding:6px"><strong>Total CAS</strong></td>
               <td style="border:1px solid #000;padding:6px"></td>
               <td style="border:1px solid #000;padding:6px"><strong>76</strong></td>
               <td style="border:1px solid #000;padding:6px"><strong>CAS 76 indicates strong commercial potential; recommended path: pursue licensing and early partnership discussions.</strong></td>
            </tr>
         </tbody>
      </table>

   • After the table (still inside the same returned string), insert two HTML line breaks `<br/><br/>` (or two blank lines `\n\n`) immediately after `</table>` to create visual separation, then append a 1–2 sentence interpretation of the CAS and implications for development/prioritization.
9) Commercialization Strategy
   • Output the Commercialization Strategy section as a Markdown numbered list. Each numbered item must be on its own line (e.g., `1. Recommendation...` followed by newline, `2. Partner targets...` etc.). Avoid paragraph text without a leading number. Keep list items concise (1–2 sentences each).
   • Example:

```markdown
1. Exclusive license to mid-size pharma with existing CNS portfolio — reduces go-to-market cost; target: Company X.
2. Co-development with device OEM for integrated DMS — leverage distribution channels; target: Company Y.
3. Pilot partnership with top-tier academic center for clinical validation — builds credibility for licensing.
```
10) Risks & Mitigations
   • Scientific, regulatory, commercial, financial; propose concise mitigations.

Required Section Order (Memo)
1. Executive Summary
2. Unmet Need
3. Mechanism of Action & Scientific Merit
4. Indications & Applications
5. Market Potential
6. Competitive Landscape
7. Intellectual Property Status
8. Research Evidence & Development Stage
9. Commercialization Strategy
10. CAS & Breakdown
11. Risks & Challenges
12. Conclusion

Citation Rules
- Use inline numeric citations [1], [2], … in order of appearance.
- End the memo with a numbered Sources list; each entry includes title/venue/date/URL and, if available, line/figure pointers like 【cursor†L12–L28】.
- Only use authoritative sources (peer-reviewed, government, major research firms); avoid generic blogs.
- do not use citations for well-known facts (e.g., disease prevalence, market size).

Strict JSON Template (fill after the memo; replace {TODAY} with today’s date):
```json
{JSON_OUTPUT}
```

Sources (Markdown table)
- After the fenced JSON block, output ONE fenced Markdown block (```markdown ... ```).
- This block must contain a structured table of sources with the following columns:
   - #: reference number (matches inline citations used in the memo)
   - Title: full title of the source
   - Venue: journal, preprint server, organization, or report author
   - Date: YYYY-MM-DD (or year if exact date not available)
   - URL: link to the source
   - Pointers: optional short pointers (e.g., "Fig 2; L12–L28") to the specific part used
- Provide at least one entry for every inline citation used in the memo. Order the table numerically by the citation number.
- Example Sources table:

```markdown
| # | Title | Venue | Date | URL | Pointers |
|---:|---|---|---:|---|---|
| 1 | Title of paper used for MoA | Nature Medicine | 2024-07-12 | https://doi.org/xxx | Fig 2; L45–L58 |
| 2 | Market report | EvaluatePharma | 2025 | https://report.example | Executive summary |
```

Note: Keep the Sources table concise but complete. If additional supporting documents were consulted but not explicitly cited, list them under an "Other references" subsection inside the same Markdown block.
 
Formatting rules
- When outputting any table (HTML or Markdown), ensure there are two blank lines after the table before the next paragraph or section. For HTML tables, include two `<br/>` tags immediately after the closing `</table>` tag. For Markdown tables, include two blank lines (i.e., `\n\n`) after the table.
   This ensures consistent spacing when the frontend renders the content.
"""