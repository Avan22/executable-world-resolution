# Figure Philosophy

The figure system exists to do one job: make the flagship empirical claim visually unavoidable. The package is not a chart collection and not a decorative supplement. It is an argument engine. Every figure must either establish the primitive, prove the flagship result, defeat substitutes, or document a failure state honestly.

The main paper must read as a compressed visual proof:

1. show the object
2. show the same-menu / same-rank / different-EWR result
3. show that the decision consequences are real
4. show that substitutes do not recover the same governance signal
5. show that the result survives adversarial stability and falsification checks

The appendix then widens, deepens, and hardens the case:

1. full matrix and partition views
2. alternative dates and robustness panels
3. benchmark and ablation detail
4. perturbation and failure artifact visuals
5. production and reproducibility visuals

The visual philosophy is premium scientific restraint. The package should feel closer to a Nature methods plate, an AER production figure, or a polished quantitative thesis defense than to a notebook export or conference slide. Beauty comes from discipline:

- quiet surfaces
- precise typography
- strong spacing
- deliberate color semantics
- dense but readable panel design
- captions that do argumentative work

No figure should need spoken explanation to be legible. No figure should hide the difficult part of the result in the appendix. The flagship result gets the largest visual real estate in the main paper and the highest annotation density in the package.

# Main Paper Figure Set

The main paper set should contain exactly 8 figures. That is enough to carry the paper without visual fatigue. Each figure is multi-panel and argument-driven.

## Figure 1. The EWR Object

Purpose: establish the measurable object before any empirical claim.

Panels:

- `A`: production hierarchy schematic `κ_t,H(ω,ω') -> K_t,H -> G_t,H(z) -> Π_t,H(B) -> thesis gates -> memo`
- `B`: pairwise capital separation matrix for one representative SPX date
- `C`: budget-indexed executable partition ribbon over the fixed budget ladder
- `D`: thesis gate strip showing ACCEPT / REROUTE / KILL / UNIDENTIFIED for canonical directions

Why it belongs in the main paper: readers must see immediately that EWR emits governance objects, not just a scalar.

## Figure 2. Flagship Plate: Same Menu, Same Rank, Different EWR

Purpose: carry the paper. This is the hero figure and should occupy a full page or two-page spread in working-paper format.

Panels:

- `A`: matched-date menu identity panel showing strike-expiry menu equivalence and flat classical rank metrics
- `B`: paired pairwise separation matrices for the two dates with common scale and aligned ordering
- `C`: budget partition comparison across the ladder for the same two dates
- `D`: local tensor eigen-spectrum comparison with tail-mode emphasis
- `E`: canonical thesis gate comparison for the same two dates
- `F`: realized nuisance-to-target contamination comparison for standardized portfolios built on each date

Why it belongs in the main paper: this is the empirical reason the primitive exists.

## Figure 3. Decision Consequence of EWR

Purpose: show that moving EWR changes actual thesis governance.

Panels:

- `A`: scatter of thesis-level capital-to-isolation under date 1 versus date 2
- `B`: category transition matrix for ACCEPT / REROUTE / KILL / UNIDENTIFIED across matched dates
- `C`: realized cleanliness outcome by thesis state transition

Why it belongs in the main paper: it converts geometry into institutional action.

## Figure 4. Benchmark Defeat

Purpose: show substitutes fail in the exact regime where EWR matters.

Panels:

- `A`: matched-pair divergence plot, EWR divergence on x-axis, strongest-benchmark divergence on y-axis
- `B`: label-flip recovery bar chart by benchmark family
- `C`: incremental governance value plot showing EWR added after the full benchmark stack

Why it belongs in the main paper: a new primitive without substitution defeat is not a new category.

## Figure 5. Contamination-Cap Inside the Feasible Set

Purpose: solve the contamination-cap problem visually and decisively.

Panels:

- `A`: solve-time contamination-constrained portfolio versus post-hoc purity-screen portfolio in target/nuisance exposure space
- `B`: capital cost versus realized nuisance reduction frontier
- `C`: realized nuisance-to-target outcome distribution for cone versus no-cone portfolios

Why it belongs in the main paper: this is the implementation choice that makes the primitive real rather than cosmetically constrained.

## Figure 6. Stress Coarsening Without Contract Loss

Purpose: show that installed resolution can collapse even when menu size and rank stay constant.

Panels:

- `A`: time series of contract count and global span rank
- `B`: time series of smallest positive tensor eigenvalue and component count at the primary budget
- `C`: highlighted stress windows with partition coarsening overlays

Why it belongs in the main paper: it reframes what “rich menu” means.

## Figure 7. Atlas Stability and Identification

Purpose: show the object is stable when it should be and honest when it is not.

Panels:

- `A`: label-agreement distribution across approved chart perturbations
- `B`: partition edit distance distribution across the same perturbations
- `C`: analytic-versus-probe tensor disagreement plot with UNIDENTIFIED threshold

Why it belongs in the main paper: a hostile reviewer must see that the system knows when not to claim identification.

## Figure 8. Governance Value Versus Forecast-Only Triage

Purpose: close the loop with the institutional user.

Panels:

- `A`: forecast-only triage versus forecast-plus-EWR triage decision table
- `B`: reroute and kill precision against realized contamination outcomes
- `C`: memo-level summary example with highlighted changes attributable to EWR

Why it belongs in the main paper: the memo is the product and this figure makes that explicit.

# Appendix Figure Set

The appendix should contain 14 figures. These are not leftovers; they are the hardening layer.

## Appendix Figure A1. Full Pairwise Separation Matrix Library

Panels:

- 4 to 8 representative dates as small multiples, each a full matrix heatmap with common ordering and scale

## Appendix Figure A2. Full Budget Partition Atlas

Panels:

- one panel per budget tier showing executable partition membership
- final panel showing component-count path over budget

## Appendix Figure A3. Historical Matched-Date Gallery

Panels:

- 6 matched-date mini-plates, each reduced version of the flagship plate

## Appendix Figure A4. Benchmark Detail by Family

Panels:

- span rank
- local Jacobian rank
- Greek rank
- cheapest-hedge proxy
- naive friction screen
- simplified superhedging proxy

## Appendix Figure A5. Ablation Package

Panels:

- remove spreads
- remove margin
- remove concentration caps
- remove contamination cone
- terminal-state-only worlds
- raw strike-grid chart
- long-only restriction

## Appendix Figure A6. Menu-Expansion Value

Panels:

- greedy block-addition path for blind-subspace reduction
- pairwise-cost improvement path
- thesis acceptance gain path
- final block ranking table as a dot plot

## Appendix Figure A7. Tensor Geometry Detail

Panels:

- analytic tensor heatmap
- probe-estimated tensor heatmap
- eigenvector loading plot
- disagreement residual heatmap

## Appendix Figure A8. Thesis Library Deep Dive

Panels:

- one row per canonical thesis
- capital-to-isolation distribution
- contamination score distribution
- state frequency by date regime

## Appendix Figure A9. Realized Attribution Detail

Panels:

- target P&L
- nuisance P&L
- residual P&L
- nuisance-to-target ratio by thesis and date

## Appendix Figure A10. Quote and Duplication Stability

Panels:

- one-tick perturbation cost CV
- duplication invariance relative error
- feasibility retention under quote perturbation

## Appendix Figure A11. Atlas Reparameterization Robustness

Panels:

- affine map perturbations
- quantile bandwidth perturbations
- skew-definition perturbations
- node-resampling perturbations

## Appendix Figure A12. Failure Artifacts

Panels:

- UNIDENTIFIED dates
- chart under-resolved dates
- primitive not identified dates
- view not executable dates

## Appendix Figure A13. Production Artifact Lineage

Panels:

- run lineage DAG
- artifact hash chain
- example persisted manifest excerpts

## Appendix Figure A14. Memo Appendix Set

Panels:

- 4 full institutional memo exemplars in reduced scale, chosen to span ACCEPT, REROUTE, KILL, and UNIDENTIFIED states

# Flagship Figure Design

The flagship result must be a two-page figure plate in working-paper format and a full-page compressed plate in journal format. This is not optional. No smaller treatment can carry the burden of proof.

Use a paired-date dashboard with six panels arranged in a `2 x 3` structure.

Top row:

- `A`: Menu and rank parity
- `B`: Pairwise separation matrices
- `C`: Budget partition ladder comparison

Bottom row:

- `D`: Tensor eigen-spectrum comparison
- `E`: Thesis gate comparison
- `F`: Realized nuisance-to-target outcome comparison

Detailed design:

## Panel A. Menu and Rank Parity

Show a sparse strike-expiry lattice for both dates with overlapping marks, plus a compact metrics table directly below:

- instrument count
- expiry count
- strike count
- global span rank
- local Jacobian rank
- Greek rank

All parity metrics should be visually quiet and deliberately similar. The panel should make it obvious that classical menu diagnostics are not the reason for the later divergence.

## Panel B. Pairwise Separation Matrices

Two square heatmaps side by side, same world ordering, same color normalization, same masking policy, same annotation policy. Put the absolute common scale bar centered below both matrices. Add a thin contour or bracket around the block that changes most. Do not annotate every cell. Annotate only the block-level pattern shift.

## Panel C. Budget Partition Ladder

Use a layered alluvial-band or rung-ladder chart, one rung per budget, one column per date, with worlds grouped into connected components by color family. The chart should show how separability refines with budget and how the refinement path differs across dates. Avoid network hairballs; use ordered partition ribbons instead.

## Panel D. Tensor Eigen-Spectrum

Use log-scaled lollipop spectra with matched ordering and tail-mode emphasis. Overlay date 1 and date 2 in the same axes, but with a shaded tail region and a clear annotation on the first materially different small eigenvalue. Add a mini inset for blind-subspace dimension.

## Panel E. Thesis Gate Comparison

Use a horizontal thesis strip: one row per canonical thesis, two columns for the two dates, each cell containing the gate color and the capital-to-isolation number. Add a right-side marker for contamination score. This is superior to a stacked bar because the reader needs thesis-specific governance, not aggregate counts.

## Panel F. Realized Contamination Outcome

Use grouped interval plots for each thesis:

- target P&L
- nuisance P&L
- nuisance-to-target ratio

Plot date 1 versus date 2 side by side with identical scaling. Add a thin reference band at the acceptable nuisance threshold. The reader should see that the date with better EWR produces cleaner realized expression.

Why this layout is strongest:

- it begins from parity
- moves through geometry
- then moves through governance
- and ends in realized consequence

That is the full causal visual chain.

# Chart-Type Decisions by Empirical Object

## Pairwise Separation Matrix

Best chart type: reordered square heatmap with structured masking and common-color normalization.

Why:

- preserves full pairwise structure
- supports cluster/block reading
- makes aliasing and separability visible immediately

Inferior alternatives:

- tables are unreadable
- network diagrams are too unstable visually
- PCA projections destroy the object

## Resolution Tensor Eigen-Spectrum

Best chart type: log-lollipop spectrum with matched overlays and tail shading.

Why:

- eigenvalue spacing matters
- small modes matter more than top modes for blind subspace
- lollipops emphasize ordered discrete spectrum without bar-chart heaviness

Inferior alternatives:

- plain lines flatten the small modes
- bars overweight the baseline
- pie or area graphics are unacceptable

## Executable Partition Over Budgets

Best chart type: ordered partition ribbon / alluvial ladder.

Why:

- the object is refinement across budgets
- membership and splitting are both visually visible

Inferior alternatives:

- separate network graphs are cluttered
- stacked bars hide identity persistence
- Sankey-style freeform flows look ornamental and unstable

## Thesis Gating Summary

Best chart type: thesis strip table with embedded numeric subannotations.

Why:

- governance is thesis-specific
- the four-state outcome is categorical but must remain tied to capital and contamination values

Inferior alternatives:

- pie charts erase thesis identity
- pure bar charts hide state transitions

## Realized Nuisance-to-Target Decomposition

Best chart type: grouped interval plot with aligned zero line and threshold band.

Why:

- readers need both sign and magnitude
- uncertainty or date-to-date dispersion can be layered cleanly

Inferior alternatives:

- stacked bars confuse positive and negative nuisance
- single summary ratios hide target failure cases

## Benchmark Defeat

Best chart type: divergence scatter plus recovery-rate dot plot.

Why:

- scatter shows regime where EWR moves and substitutes do not
- dot plot shows benchmark label-recovery failure compactly

Inferior alternatives:

- simple bars lose the geometry of mismatch
- ROC-style plots are too generic for the question

## Ablation Contrasts

Best chart type: coefficient-style contrast plot centered on the full model as baseline.

Why:

- makes directional change versus the production build explicit
- supports many ablations without visual overload

Inferior alternatives:

- grouped bars become unreadable past a few ablations

## Stability and Perturbation

Best chart type: violin plus swarm or ridge plots with threshold rules drawn explicitly.

Why:

- these are distributional diagnostics, not single numbers

Inferior alternatives:

- only reporting averages hides failure tails

## Menu-Expansion Value

Best chart type: step path plus ranked marginal-contribution dot chart.

Why:

- expansion is sequential
- marginal value ranking must remain visible

Inferior alternatives:

- heatmaps obscure the greedy path
- cumulative bars hide diminishing returns

## Failure Artifacts

Best chart type: diagnostic plates with gray-state styling and explicit failure banners.

Why:

- failure states are first-class outputs
- they should look distinct from valid production figures

Inferior alternatives:

- burying failures in tables or footnotes is unacceptable

# Visual Style Guide

The visual system must be unified across every figure in the paper and appendix.

## Typography

Use exactly two type families:

- serif for figure titles and major panel headers: `STIX Two Text`, `Source Serif 4`, or `TeX Gyre Termes`
- sans for axes, ticks, legends, and notes: `Inter`, `Source Sans 3`, or `Helvetica Neue`

Hierarchy:

- figure title: serif, semibold, 11.5 to 12.5 pt
- panel label: sans, bold, 10 pt
- axis title: sans, medium, 9 pt
- tick labels: sans, regular, 8 pt
- annotation notes: sans, regular, 7.5 to 8 pt
- caption body: serif or journal body font, 8.5 to 9 pt

Do not mix more families. Do not use default matplotlib DejaVu in the final exports.

## Axis Philosophy

- show only the ticks needed to decode the scale
- no top and right spines
- left and bottom spines in light neutral gray
- gridlines only where they help comparison, and always faint
- zero lines slightly stronger than gridlines
- identical axes for matched comparisons unless there is a compelling reason not to

## Panel Labeling

- upper-left outside the plotting region when possible
- labels `A, B, C...` in bold sans
- titles short and declarative, never sentence-like

## Legend Style

- legends outside the data region whenever possible
- direct labeling preferred for two-series comparisons
- no legend boxes unless absolutely necessary
- state legends use fixed color chips in a single shared legend for the entire figure set

## Color Logic

Use a restrained palette with role-based semantics:

- EWR primary: deep midnight blue
- comparison date or secondary EWR object: muted steel blue
- benchmark family: graphite, slate, muted green, muted ochre, muted brick
- ACCEPT: cool deep blue-green
- REROUTE: amber-gray
- KILL: deep oxide red
- UNIDENTIFIED: neutral graphite violet-gray

Heatmaps:

- use a custom sequential palette for capital separation, from pale stone-blue to deep navy
- use a diverging palette only for signed deltas, centered at zero
- never use rainbow, jet, or high-chroma viridis clones for main paper heatmaps

## Line-Weight Hierarchy

- primary line: 1.8 to 2.2 pt
- secondary line: 1.2 to 1.5 pt
- reference threshold: 0.9 pt dashed
- gridline: 0.4 pt

## Background Treatment

- white or near-white background
- no panel shading unless used to indicate failure-state or tail-region emphasis
- mild neutral panel separators only in dense multi-panel plates

## Uncertainty Bands

- use translucent ribbons with 12% to 18% opacity
- uncertainty never overwhelms the center line
- if confidence intervals are not the right object, do not fake them; use distribution plots instead

## Annotation Style

- use short sentence fragments
- attach annotations to the relevant region with fine leader lines
- use no more than 2 to 4 annotations in any single panel
- annotation text should state the inference, not restate the axis

## Small Multiples

- identical scales
- identical orderings
- identical color mapping
- titles only where the dimension changes

## Matrix Rendering

- square cells
- thin white or light-gray separators only if needed
- masked infeasible cells in a uniform light neutral tone
- optional cluster boundary guides in hairline strokes

## Failure-State Rendering

- use a grayscale or desaturated treatment with one accent failure color
- add an explicit banner: `UNIDENTIFIED`, `CHART UNDER-RESOLVED`, or `VIEW NOT EXECUTABLE`
- failure figures must look deliberate, not broken

# Caption Standard

Every caption must have four moves in this order:

1. what is shown
2. how to read it
3. what the result is
4. why it matters

Length target:

- main paper: 80 to 140 words
- appendix: 50 to 110 words

Caption template:

`Figure X shows [object and sample]. Darker/larger/higher elements indicate [reading rule]. The key result is [specific finding, with the comparison named explicitly]. This matters because [decision or identification consequence].`

Caption rules:

- no hype
- no unexplained acronyms beyond those already defined in the paper
- no vague phrases like “clearly shows”
- no burying the result in a final clause
- if a panel uses a threshold, name it
- if axes are shared, say so when relevant

# PDF Figure Book Design

The figure package should also be assembled into a standalone figure book PDF, separate from the paper draft.

Order:

1. cover page
2. contents page
3. main paper figures
4. appendix figures
5. stability and falsification section
6. failure artifact section

## Cover Page

Minimal and premium:

- title: `Executable World Resolution: Figure Book`
- subtitle: study vintage, market, and horizon
- one quiet geometric motif drawn from the tensor or partition visual language
- no collage of charts on the cover

## Contents Page

List every figure with:

- figure number
- short title
- page number
- one-line purpose

## Page Design

- generous margins
- figure centered with caption directly below
- no orphaned captions
- for two-page hero plates, reserve the spread and suppress stray headers/footers

## Export Rules

- main paper figures exported as vector PDF and high-resolution PNG
- appendix figures same
- figure book assembled from vector-first assets
- RGB version for screen, CMYK-safe export profile for print if required
- minimum 300 dpi for rasterized subcomponents
- no anti-aliased text rasterization if avoidable

# Reproducible Plotting Pipeline

The plotting system should be deterministic and separated from empirical computation.

Repository addition:

```text
src/ewr/figures/
├── __init__.py
├── style.py
├── registry.py
├── transforms.py
├── captions.py
├── builders/
│   ├── figure_01_object.py
│   ├── figure_02_flagship.py
│   ├── ...
│   └── appendix_a14_memo_set.py
└── book.py
```

Pipeline rules:

- each figure builder consumes only persisted artifacts, never live service objects
- each figure builder has a manifest of required inputs and output filenames
- every figure export receives a style version hash
- captions are generated from deterministic templates plus figure-specific summary statistics
- the figure book PDF is assembled by a deterministic build script with fixed ordering

Input layer:

- parquet or json artifacts already persisted by the empirical system
- optional figure-ready summary tables, but those must themselves be generated deterministically from primary artifacts

Output layer:

- `figures/main/figure_01_object.pdf`
- `figures/main/figure_01_object.png`
- ...
- `figures/appendix/figure_a14_memo_set.pdf`
- `figures/book/EWR_figure_book.pdf`

Determinism rules:

- fixed random seeds for any layout procedure such as clustering-based row ordering
- canonical world ordering persisted and reused across all related figures
- style tokens centralized in one style module
- exact same caption regenerated from the same artifacts on replay

Build command philosophy:

- one command for all main figures
- one command for appendix only
- one command for full figure book
- one command for a single figure during development

# Forbidden Design Failures

- default matplotlib styling in final exports
- inconsistent fonts across figures
- saturated rainbow heatmaps
- legends floating over dense data
- tiny labels that require zooming
- panel aspect ratios chosen by default rather than by object geometry
- heavy gridlines
- dark backgrounds
- 3D charts of any kind
- gratuitous interactivity in the production package
- Sankey hairballs for partitions
- unstructured network spaghetti for pairwise matrices
- mixed color semantics across figures
- captions that only describe the data and not the result
- oversized decorative titles
- excessive annotation clutter
- inconsistent world ordering across related panels
- hiding failure states in appendix tables only
- any visual choice that makes the paper look like a slide deck

# Data Integrity Rules for Plotting

Acceptable transformations:

- reordering matrices by a deterministic persisted clustering order
- log scaling when the object spans orders of magnitude
- standardized budget ladders and normalized axes where the paper defines those objects
- winsorization only if pre-registered and disclosed, and only for clearly identified display convenience panels
- aggregating across matched pairs when the disaggregated gallery is also available in the appendix
- smoothing only for time-series trend context panels, never for the flagship matched-date comparisons

Unacceptable transformations:

- changing color scales across directly compared matrices
- clipping tails without marking the clipping
- omitting failed dates from stability distributions without explicit disclosure
- collapsing ACCEPT/REROUTE/KILL/UNIDENTIFIED into binary good/bad categories in the main evidence figures
- summarizing contamination only by mean when sign and dispersion matter
- averaging across theses where thesis identity is the whole governance object
- using different world orderings across the two dates in the flagship plate
- swapping absolute scales for normalized scales when the claim is about deployable capital
- replacing actual failure panels with “not shown” notes

# Final Verdict

The exact figure package that makes EWR feel undeniable is an 8-figure main paper anchored by one oversized flagship plate and a 14-figure appendix that hardens every weak flank. The paper is carried by four figures above all others:

- Figure 2, the flagship same-menu / same-rank / different-EWR plate
- Figure 4, benchmark defeat
- Figure 5, contamination cone inside the feasible set
- Figure 7, atlas stability and identification

The oversized hero figure must be Figure 2. It should be the image a hostile reviewer remembers after reading the paper. Figure 4 and Figure 5 should be the secondary hero figures because they defend the primitive against the two easiest criticisms: “a simpler metric does the same thing” and “your purity control is post-hoc cosmetic.”

What makes the package truly 10/10 rather than merely competent is not extra polish alone. It is disciplined visual argument:

- the flagship result gets the largest, clearest, most information-dense treatment
- every comparison uses common scales and preserved identity
- captions state the inference without rhetoric
- failures are rendered as seriously as successes
- the whole package looks like one system made by one mind

If the visual package is executed this way, the figures will not just accompany the paper. They will carry it.
