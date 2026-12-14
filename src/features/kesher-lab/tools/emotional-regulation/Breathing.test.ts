import { describe, expect, it } from 'vitest';
import { breathPhase } from './breathPhase';
describe('breath guide phases',()=>{it('alternates without breath holds',()=>{expect([0,3,4,7,8,12].map(breathPhase)).toEqual(['in','in','out','out','in','out']);});});
