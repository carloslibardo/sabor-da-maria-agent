# Feature Specification: What is left after packaging, gas and electricity

**Feature Branch**: `007-kitchen-costs`

**Created**: 2026-12-23

**Status**: Implemented

**Input**: "How would it be to calculate and include the costs of gas, energy and packaging inside the agent", approved as a second calculation that
leaves the ingredient cost of the challenge as it is.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - She sees what the packaging takes (Priority: P1)

After choosing a price, Dona Maria tells what she paid for the pack and how many come in it. She sees the cost of one and her profit after it.

**Why this priority**: it is exact, every delivery needs it, and it may come out of the R$ 80.00.

**Independent Test**: a pack of 100 for R$ 35.00 is R$ 0.35 a portion.

**Acceptance Scenarios**:

1. **Given** a chosen price, **When** she tells the pack, **Then** both profits appear and the ingredient cost and the minimum price do not change.
2. **Given** she still has to buy it, **When** it does not fit the R$ 80.00, **Then** it is refused with the amount that is over.
3. **Given** the price does not pay for it, **When** it is saved, **Then** she is warned and sees the price that pays for everything.

### User Story 2 - She has an idea of the gas and the electricity (Priority: P2)

She tells what she paid for the cylinder and what her bill says. The consultant answers with an estimate and says that it is one.

**Acceptance Scenarios**:

1. **Given** a recipe with burner and oven minutes, **When** she tells the price of the cylinder, **Then** the gas of one portion appears.
2. **Given** an oven whose kind is unknown, **When** the dish uses it, **Then** the consultant asks before counting it.
3. **Given** she does not know a price, **When** the account is shown, **Then** that part is listed as missing and no price is made up.

### Edge Cases

- The whole bill in place of the price of one kWh is refused as unusual.
- Fire or oven time longer than the recipe is refused.
- A cooked dish that leaves the menu keeps the packs it used.
- A state saved before this feature still opens.

## Requirements *(mandatory)*

- **FR-001**: The ingredient cost, minimum price and first profit MUST NOT change.
- **FR-002**: Every price MUST be a number she said, and is saved only after her yes to a question that shows it.
- **FR-003**: What she did not tell MUST be shown as missing.
- **FR-004**: Packaging still to be bought MUST come out of the R$ 80.00.
- **FR-005**: Gas and electricity MUST be called estimates.
- **FR-006**: The consultant MUST offer this once, after the price, and accept a no.

## Success Criteria *(mandatory)*

- **SC-001**: The numbers match an account made by hand.
- **SC-002**: In a real conversation, what she does not know is never filled in.
- **SC-003**: Every earlier test still passes.
