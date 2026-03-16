# Spatial Grounding — A Known Limitation of This Demo

This technical test includes directional queries — where are the bathrooms, how do I get to a given floor — as an edge case to handle. The facilities tool in this demo answers these using keyword matching over a flat list of records; in production, the natural extension is a live knowledge base with retrieval-augmented generation. This is both best practice and sufficient for many use cases — but it sidesteps a deeper problem that any physically-deployed AI assistant must eventually confront: **spatial grounding**.

## The Failure Mode

The dominant failure mode for physically-deployed AI assistants is not hallucination in the traditional sense. It is confident, well-retrieved, structurally correct responses that are **spatially wrong** — because the system has no model of where it is, or what is physically true from that position.

A concrete example. A visitor asks how to get to the nearest accessible toilet: the knowledge base is accurate and complete; the retrieval system works; the LLM performs well. The agent responds:

> "The accessible toilet is on floor 2, east corridor. To get there, you must..."

Things to consider:
- The agent is deployed on floor 4, west wing. (How does the agent know where it is? How would the agent handle redeployment at a different location?)
- The most direct route to the floor 2 east corridor - ***from the agent's current position*** - requires staff keycard access and is not a step-free route. (How does the agent reason about traversal? Or accessibility in a spatial environment?)
- The lift serving the target corridor is temporarily out of service. (How is the knowledge base updated to reflect live changes in operation protocol/facilities?)

No standard anti-hallucination technique addresses these issues. The failure is not in the language model or the retrieval strategy — it is structural. It stems from two absences:
1. The **absence of a spatial model**: a structured representation of the environment that encodes position, adjacency, access conditions, and live state — things a flat knowledge base fundamentally cannot represent.
2. The **lack of structured, interpretable and auditable spatial reasoning**: an explainable mechanism to reason about and traverse the spatial environment to inform responses.

## Why Accessibility Makes This Unavoidable

The failure mode becomes significantly more consequential when accessibility is considered. An agent directing a wheelchair user to the stairs — because the staircase is the primary route in the knowledge base and the accessible alternative is not surfaced in the retrieval process — is not merely unhelpful. In a public commercial building, it may constitute a breach of accessibility legislation.

Multi-step accessible navigation requires more than a correct fact (the primary task of best practice retrieval pipelines). It requires knowing the user's current position, the sequence of decision points on the route, the access conditions at each, and directions that update as the user's facing direction changes. **A flat knowledge base cannot model this.** It must be reasoned over from a live spatial representation.

## Why This Is Out of Scope Here — and What a Solution Requires, and When

Solving spatial grounding properly is tractable, however it is a non-trivial architectural problem, firmly out of scope for this technical test. The keyword approach used here to retrieve static information is entirely appropriate for the demo's scale and purpose (as well as for early prototypes and deployments).

This document serves to make clear that the limitation is understood, that the failure modes have been thought through, and to invite discussion about my thoughts on feasible and scalable solutions: A scalable production deployment would require a data architecture purpose-built for auditable spatial reasoning — not a better retrieval strategy on top of an existing knowledge base.

This problem is adjacent to ones that I have been working on for some time. I raise it here because, in my experience, spatial grounding and position-relative reasoning are far easier to address when identified and designed for early — rather than retrofitted to a matured solution. Work in regulated and safety-critical domains (autonomous vehicles, accounting/finance, critical infrastructure) has reinforced this: it is never too early to be aware of potential downstream compliance requirements. In Venaglass' setting - in light of legislation like Approved Document M, Equality Act 2010, etc. - designing for accessibility, interpretability and auditability from the outset (a "compliance-driven development" approach) is substantially less costly than doing so after the fact.
