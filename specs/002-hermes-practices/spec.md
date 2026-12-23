# Feature Specification: Align the consultant with verified Hermes practices

**Feature Branch**: `002-hermes-practices`

**Created**: 2026-12-22

**Status**: Draft

**Input**: "Are we following the full best practices? Evaluate each decision and each architecture decision. If we could achieve a better and scalable result, go ahead, and plan it with Spec Kit before building."

Every item below was confirmed in the Hermes source (`e4daf7d`), in the installed profile or by running the current code. Ideas from the
guides that did not survive that check are listed in `plan.md`, with the reason.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Her question is never taken as an answer (Priority: P1)

Dona Maria asks "Tenho que ter forno?" and the consultant writes down that she has an oven. A dish that needs one can then enter the menu, and
she buys food she cannot cook. The project promises that a question is not an answer, so this breaks its main rule.

**Why this priority**: it is the only finding that can cost her money.

**Independent Test**: say each question to the consultant's tools and check that nothing is recorded, then say each real answer that ends in a
question mark and check that it is still recorded.

**Acceptance Scenarios**:

1. **Given** nothing is known about her oven, **When** she says "Tenho que ter forno?", **Then** the oven stays unconfirmed.
2. **Given** she was asked about the oven, **When** she says "Tenho forno?", **Then** the oven stays unconfirmed and she is asked directly.
3. **Given** she was asked about the oven, **When** she says "Tenho forno, né?" or "Tenho forno sim, serve?", **Then** the oven is confirmed.
4. **Given** a workaround was proposed, **When** she only asks whether it works, **Then** it is not recorded as working.

---

### User Story 2 - What she refused and taught is never the first thing forgotten (Priority: P2)

After many conversations there are many open dishes. The summary that the consultant reads on each turn has a size limit, and today the kitchen,
the refused dishes and the lessons are what gets cut.

**Why this priority**: it makes her repeat herself, which is what the memory exists to avoid. No wrong purchase follows, because the tools keep
the facts.

**Independent Test**: build a state with thirty open dishes, one refused dish and one lesson, and read the summary.

**Acceptance Scenarios**:

1. **Given** thirty open dishes, **When** a new turn starts, **Then** her kitchen, the refused dish and the lesson are all in the summary.
2. **Given** she said a dish took 100 minutes, **When** a new conversation starts, **Then** the summary carries that time.

---

### User Story 3 - The consultant carries only its own procedures and stays in character (Priority: P2)

The installed profile lists 42 procedures that have nothing to do with a kitchen beside its own four, cuts the text that says when to use each
of the four, reviews her memory with nobody watching, and shows tool names in her chat on messaging channels.

**Why this priority**: it affects every message, in cost and in clarity, but no recorded conversation went wrong because of it.

**Independent Test**: install the profile in a clean place and read the list of procedures and the settings.

**Acceptance Scenarios**:

1. **Given** a clean install, **When** the procedures are listed, **Then** only the four of the project and the one Hermes requires appear.
2. **Given** the list the model sees, **When** each of the four is read there, **Then** its text is whole and says when to use it.
3. **Given** a long conversation, **When** ten messages pass, **Then** no unattended pass writes to her memory.
4. **Given** she talks on a messaging channel, **When** the consultant works, **Then** no tool name or system notice appears.

---

### User Story 4 - The install works and the documents say what is true today (Priority: P2)

Someone who evaluates the project follows the install steps once, gets the version that was tested, and reads counts and limits that match the code.

**Why this priority**: an untested version could open the chat without the plugin, which means without any of the checks.

**Independent Test**: compare each number and limit in the documents with the code and the test run.

**Acceptance Scenarios**:

1. **Given** the documents, **When** the counts are compared with a test run, **Then** they match or say which date they belong to.
2. **Given** an older Hermes, **When** the profile is installed, **Then** the install stops and says which version is needed.
3. **Given** a standard install, **When** the contract script runs as written in the README, **Then** it finds Hermes.
4. **Given** the learning part, **When** a reader looks for proof, **Then** the document says what has only unit tests and no measured conversation.

### Edge Cases

- A question joined to a list ("Tenho forno e batedeira?") is still a question.
- "Tenho sim?" carries an explicit yes, so it stays an answer.
- An answer and a question in different sentences ("Tenho. Serve?") are read apart, as today.
- A person who already installed the profile keeps the 42 procedures until they opt out, because an update does not delete them.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: A fact MUST NOT be confirmed by a sentence in which the claim itself is what she asks.
- **FR-002**: "Tenho que" and "tenho de" MUST NOT count as having something.
- **FR-003**: An answer followed by a tag or by another question in the same sentence MUST keep being accepted.
- **FR-004**: The same rule MUST apply to workarounds.
- **FR-005**: When the turn summary does not fit, open dishes MUST be cut before the kitchen, the refusals and the lessons.
- **FR-006**: The real cooking time she reports MUST reach later conversations.
- **FR-007**: A clean install MUST carry only the project's procedures and the one Hermes requires.
- **FR-008**: The text of each procedure in the index MUST fit the default limit and say when to use it.
- **FR-009**: No unattended pass may write to her memory, and saving during the conversation MUST keep working.
- **FR-010**: Messaging channels MUST NOT show tool names or memory notices.
- **FR-011**: The profile MUST refuse a Hermes older than the tested version, and the README MUST install the tested one.
- **FR-012**: No existing test, evaluation check, judge or frozen scenario may be loosened.

### Key Entities

- **Turn summary**: what the consultant knows, sent with each of her messages, with a fixed size limit.
- **Procedure**: a text the consultant loads when needed; only its first characters are always visible.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: None of the question phrases listed in the tests is recorded as a fact, and every listed real answer still is.
- **SC-002**: With thirty open dishes, the kitchen, the refusals and the lessons are present in 100% of the summaries.
- **SC-003**: A clean install lists at most 5 procedures, down from 46.
- **SC-004**: All unit, contract and end-to-end tests that passed before still pass.
- **SC-005**: Real conversations with the new version keep buying only for dishes she can cook.

## Assumptions

- She talks through the terminal today. Messaging channels are configured and not connected, so FR-010 is checked in the settings.
- The measured results of December describe the version before this change, and the documents say so.
