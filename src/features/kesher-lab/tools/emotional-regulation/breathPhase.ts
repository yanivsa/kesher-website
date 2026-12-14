export function breathPhase(elapsed: number) { return elapsed % 8 < 4 ? 'in' : 'out'; }
