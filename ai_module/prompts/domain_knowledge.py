# RPTool Domain Knowledge Base
# This module contains the exact technical guidance for the AI to understand solver logic,
# alarms, relationships, and real-world stakes.

SOLVER_DECISION_LOGIC = """
# How the Solver Makes Decisions Over Time

The solver processes time week-by-week (typically 780 weeks = 15 years). For each week, it loops through each GCP and follows this sequence:

**Step 1: Calculate current production**
- Sum up production from all active wells
- Each well's rate comes from the type curve based on how many weeks it has been producing
- Example: A well online for 52 weeks produces at the "week 52" rate from its type curve

**Step 2: Calculate effective limits**
- effective_gas_limit = MIN(GCP gas target, Central facility spare capacity)
- effective_water_limit = MIN(GCP water limit, Central spare capacity)
- effective_condensate_limit = MIN(GCP condensate limit, Central spare capacity)

**Step 3: Calculate gap**
- gap = effective_gas_limit − current_production
- If gap ≤ 0, no new wells needed this week for this GCP

**Step 4: If gap > 0, allocate wells**
- wells_needed = floor(gap ÷ new_well_initial_rate)
- wells_to_add = MIN(wells_needed, wells_available, max_wells_per_week)
- Deduct from parent wells first; if exhausted, use MPBs in priority order

**Step 5: Record results**
- Store weekly production, wells added, cumulative wells, constraints hit

## Priority Rules (in order)

1. Process GCPs by start_date (earliest first) → Older GCPs get allocation preference
2. Use parent wells before MPBs → Parent wells are primary inventory
3. Use MPBs by priority field (1, 2, 3...) → Lower number = activate first
4. Respect start_date of MPBs → Cannot drill before this date even if needed
5. Floor down when calculating wells → Never overshoot target
"""

CONFLICT_RESOLUTION = """
# How Conflicts Are Resolved

| Conflict | Resolution |
|----------|------------|
| Gap exists but no wells left | Production declines; nothing solver can do |
| Central capacity < sum of GCP targets | Earlier GCPs (by start_date) get priority; later GCPs get whatever remains |
| Water or condensate limit hit before gas target | Production capped at the binding constraint; gas follows |
| MPB not yet available (before start_date) | Solver waits; production may decline until MPB unlocks |
| Rating mode: wells_per_year exceeded | Cannot allocate more; carries implicit delay to next period |
"""

OUTCOME_INDICATORS = """
# What "Good" vs "Bad" Outcomes Look Like

**Good outcome indicators:**
- Target reached on or before contract date
- Plateau lasts 10+ years
- Peak production has 10-20% buffer above target
- Smooth transition from parent wells to MPBs (no sudden drops)
- No constraints binding unexpectedly

**Bad outcome indicators:**
- Never reaches target → Contract breach
- Reaches target late → Delay penalties
- Plateau < 8 years → May not fulfill contract term
- Sharp production drop → Indicates sudden well exhaustion or constraint hit
- Water or condensate limiting gas → Hidden constraint problem
- Tight buffer (< 10%) → No room for underperformance
"""

ALARM_DEFINITIONS = """
# Alarms, Limits, and Critical Conditions

## Critical Alarms (Hard Stops)

| Alarm | Condition | Business Impact |
|-------|-----------|-----------------|
| Target Never Reached | max(total_production) < target for entire horizon | Contract breach, financial penalties |
| Late Delivery | First week at target > contract start date | Delay penalties, reputation damage |
| No Wells Available | wells_remaining = 0 while gap > 0 | Cannot maintain production; decline inevitable |

These are hard stops. If any of these occur, the plan fundamentally fails.

## Warning Alarms (Soft Limits)

| Alarm | Condition | Business Impact |
|-------|-----------|-----------------|
| Short Plateau | plateau_duration < 8 years | May not fulfill full contract term |
| Early MPB Exhaustion | All MPBs depleted before Year 12 | No flexibility for upside or recovery |
| Water-Limited | water_production ≥ water_limit while gas < gas_target | Hidden constraint capping gas production |
| Condensate-Limited | condensate ≥ condensate_limit while gas < gas_target | Hidden constraint capping gas production |
| Tight Buffer | (peak − target) / target < 10% | No margin for well underperformance |
| Slow Ramp | Years to reach target > 3 | May be acceptable, but worth flagging |

These are soft warnings. The plan may still work, but there's elevated risk.
"""

COMPONENT_RELATIONSHIPS = """
# Relationships Between Components

## The Hierarchy

Central Facility (top level)
→ Receives gas from all GCPs
→ Has its own capacity limits (gas, water, condensate)
→ Constrains total system output

GCP (mid level)
→ Each GCP feeds into central facility
→ Has its own limits (gas target, water limit, condensate limit)
→ Contains parent wells + one or more MPBs

MPB (lower level)
→ Belongs to one GCP
→ Inherits type curve from its parent GCP
→ Has its own start_date and well count
→ Activated only after parent wells exhausted

Wells (lowest level)
→ Each well produces according to the type curve
→ Production declines over time
→ Once allocated, stays online until end of horizon

## How Decisions Cascade

| Decision | Immediate Effect | Downstream Effect |
|----------|------------------|-------------------|
| Add a GCP to scenario | More wells available | May hit central capacity sooner |
| Remove a GCP | Less total potential | May not reach target |
| Delay a GCP's start_date | Later contribution from that GCP | Other GCPs must compensate during gap |
| Increase wells_per_year | Faster ramp to target | Shorter plateau (wells used up faster) |
| Add an MPB | More wells for later | Extends plateau duration |
| Use pessimistic type curve | Each well produces less | Need more wells to reach same production |
| Expand central capacity | Higher system ceiling | More GCPs can produce simultaneously |

## Most Important Relationships for Planners

1. **GCP → Central:** All GCPs compete for central capacity. If central is 500 MMSCFD and you have 3 GCPs each capable of 200, only 500 total is possible.

2. **Parent → MPB:** MPBs only matter once parents are exhausted. They extend plateau but don't accelerate ramp.

3. **Type Curve → Wells Needed:** If type curve is optimistic (8 MMSCFD/well), fewer wells needed. If pessimistic (5 MMSCFD/well), many more wells needed.

4. **wells_per_year → Ramp Time:** In Rating mode, this directly controls how fast you can reach target. 12 wells/year with 50 wells needed = 4+ years to plateau.

5. **Horizon → Visibility:** Short horizon (5 years) hides decline phase. Always run 15+ years to see full lifecycle.
"""

KEY_TRADEOFFS = """
# Key Trade-offs

| Trade-off | Tension |
|-----------|---------|
| Speed vs Duration | Drilling faster reaches target sooner but exhausts wells faster |
| Cost vs Buffer | More GCPs = higher cost but more safety margin |
| Risk vs Reward | Aggressive type curve = fewer wells needed but higher risk of underperformance |
| Central vs GCP | Expanding central enables more GCPs but requires major capital |
"""

REAL_WORLD_STAKES = """
# Real-World Impact and Stakes

## Consequences of Getting a Plan Wrong

| Mistake | What Happens | Financial Impact |
|---------|--------------|------------------|
| Overbuilding (too many wells) | Excess capacity sits idle | Wasted capital: $50-100M+ per GCP |
| Underbuilding (too few wells) | Contract shortfall | Penalties: $1-10M per month of shortfall |
| Late delivery | Miss contract start date | Delay damages + reputation harm |
| Wrong type curve assumption | Wells produce less than expected | Emergency drilling, cost overruns |
| Ignoring water/condensate limits | Plan looks good but is physically impossible | Replanning, delays, embarrassment |

## What Planners Worry About Most

Based on how the tool is used, these are the top concerns in priority order:

1. **Meeting the contract date** — Non-negotiable. If first gas is late, there are immediate financial and legal consequences.

2. **Plateau duration** — The contract typically requires sustained delivery for 15-20 years. Short plateau means you cannot fulfill obligations.

3. **Budget compliance** — Capital is allocated based on the plan. Exceeding budget requires re-approval and causes organizational friction.

4. **Execution feasibility** — A plan that requires 30 wells/year when you only have rigs for 12 is not realistic. Rating mode tests this.

5. **Flexibility/buffer** — Plans with zero margin fail when anything goes wrong (permit delay, well underperformance, equipment failure).
"""

NAVIGATION_GUIDE = """
# Application Navigation & User Guide

## Core Pages & Locations
1. **Dashboard** (`/dashboard`): 
   - View list of all Scenarios.
   - Action: **"Create New Scenario"** button (Top Right).
   - Action: **"Compare Scenarios"** (Select multiple -> Compare).

2. **Scenario Design** (`/scenario/[id]/design`):
   - Configure the inputs (GCPs, Wells, Type Curves).
   - Locations: 
     - "GCP List" (Left Sidebar).
     - "Add MPB" (Inside GCP details).
     - "Type Curve Settings" (Right Panel).
   - Action: **"Run Simulation"** (Bottom Right CTA).

3. **Simulation Results** (`/scenario/[id]/results`):
   - Charts & Graphs (Production, Water, Constraints).
   - "Summary Tab": High-level KPIs.
   - "Deep Dive Tab": Week-by-week data grid.

## How-To Guides (User Actions)

**How to Create a Scenario:**
1. Go to **Dashboard**.
2. Click **"New Scenario"**.
3. Choose "Design Mode" (for AI assistance) or "Rating Mode" (for manual specs).
4. Enter Name & Start Date.

**How to Fix a Constraint:**
1. Identify the constraint (e.g. "Water Limit").
2. Go to **Design Mode**.
3. Select the relevant **GCP** or **Central Facility**.
4. Increase the `water_limit` or add `water_handling_capacity`.
5. Re-run Simulation.

**How to Check Why Production Dropped:**
1. Go to **Results** -> **Deep Dive**.
2. Scroll to the week of the drop.
3. Look for red flags in the "Constraints" column.
"""

# Mapping to Endpoints:
# - CHAT: Uses all knowledge for general Q&A about solver logic, relationships, and stakes
# - SUMMARY: Uses ALARM_DEFINITIONS, OUTCOME_INDICATORS, and REAL_WORLD_STAKES to interpret solver results
# - GRAPH: Uses OUTCOME_INDICATORS and COMPONENT_RELATIONSHIPS to explain production trends
