export type FixtureLoader = () => Promise<unknown>;

// Contract-owned fixture modules are registered when the backend contract lands.
// Keeping the table explicit prevents a component from inventing a response shape.
export const fixtureLoaders: Record<string, FixtureLoader> = {};
