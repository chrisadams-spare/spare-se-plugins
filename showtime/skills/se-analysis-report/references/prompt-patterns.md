# Proven Prompt Patterns for Simulation Report Building

These patterns were developed through real SE engagements and produce consistently strong
results. Use them as templates — adapt the specifics to each agency.

## Pattern 1: Kickoff

The opening message sets the tone, audience, and scope. Include as much context as possible
upfront to minimize back-and-forth.

**Template:**
```
You are going to help me generate a simulation analysis and ROI analysis for
[AGENCY NAME] in [CITY, STATE]. I have simulated [X] days of their data
([day types, e.g., a weekday, Saturday, and Sunday]) using real-time traffic,
and have received [brief characterization of results]. I want to put together
a professional document that highlights these results.

Key details:
- Agency: [Full name and location]
- Service type: [ADA paratransit, microtransit, etc.]
- Audience: [city officials, agency leadership, board, procurement]
- Tone: [professional, easily digestible, data-driven]
```

**Why it works:** Gives the AI everything it needs to ask the right follow-up questions
and start researching immediately. The more context upfront, the fewer rounds of
clarification needed.

## Pattern 2: Research Directive

Tell the AI to be proactive about researching the agency. Don't wait for it to ask —
direct it to go find what's publicly available.

**Template:**
```
I want you to do all the research necessary to determine the ROI and efficiency
gains based off agency reports and public sentiment online. Explore all resources
to generate a positive perspective on how Spare is a great win for them.
```

**Why it works:** The AI will search NTD data, budget documents, service reports, news
articles, and public records on its own. This saves the SE significant research time
and often surfaces data the SE didn't know was publicly available.

## Pattern 3: Providing Simulation Data

When sharing your simulation results, structure them clearly. The AI needs specific
numbers, not vague descriptions.

**Template:**
```
Here are my simulation results:
- ROI data: I am able to operate their daily service with [X] trips using only
  [Y] drivers resulting in [Z] boardings per vehicle hour while maintaining
  a [N]% OTP
- Day types simulated: [weekday: X trips, Saturday: Y trips, Sunday: Z trips]
- Fleet: [vehicle count and types]
- Operators: [count]
- Service area: [approximate square miles]
```

**Why it works:** Structured data gets structured output. The AI can immediately build
comparison tables and calculate deltas against the agency's current performance.

## Pattern 4: Uploading Agency Documents

When you have the agency's actual data files, upload them with clear instructions
about what to extract.

**Template:**
```
Here is their NTD data (for all service so filter out non-relevant ones) as
well as the other files you requested. [Upload files]
```

**Why it works:** Telling the AI to "filter out non-relevant" services prevents it from
accidentally including fixed-route bus or streetcar data in the paratransit analysis.
The AI will parse the spreadsheets, identify the DR rows, and extract the right figures.

## Pattern 5: Challenging the Numbers

Always question cost figures and calculations. This is the single highest-leverage
interaction pattern — it consistently leads to stronger, more credible reports.

**Template:**
```
On page [X] you highlighted that we reduced the cost per trip from [Y] down to [Z].
How was this number calculated?
```

**Why it works:** Forces the AI to explain its methodology transparently. If it used an
industry estimate instead of real agency data, this is where you catch it and push for
the actual figures. This one interaction pattern transformed the HART report from
using generic benchmarks to using real NTD data.

## Pattern 6: Strategic Direction

You make the strategic calls. The AI handles execution. Use clear, decisive language
when directing the narrative.

**Template:**
```
Let's use the combined price for now as it is more conservative and we will
likely be able to manage some of those [contracted trips].
```

**Why it works:** Tells the AI exactly which baseline to use and why, while also
introducing the TNC internalization narrative as a secondary value driver. The AI
will incorporate both into the report structure.

## Pattern 7: Structural Feedback

When the report needs restructuring (especially if an RFP defines required deliverables),
provide the requirements directly.

**Template:**
```
That is a great start, let's start building in specific information for this agency
and their request. The following is the request as it was submitted to me:
[Paste the full RFP or simulation request text]
```

**Why it works:** Giving the AI the agency's own requirements document lets it build
a report that maps 1:1 to what they asked for. This is especially important for
formal RFP responses where missing a deliverable risks disqualification.

## Anti-Patterns to Avoid

1. **Vague kickoffs** — "Help me build a report" with no context forces multiple rounds
   of clarification. Front-load the details.

2. **Accepting the first draft without review** — The first draft is a starting point.
   Always review cost figures, check calculations, and push back on anything that
   looks like an estimate.

3. **Not uploading available documents** — If you have the agency's NTD data, budget
   book, or service overview, upload them. The AI is very effective at parsing
   spreadsheets and PDFs directly.

4. **Being vague about audience** — "City officials" vs. "technical procurement team"
   produces very different documents. Specify who will read this.
