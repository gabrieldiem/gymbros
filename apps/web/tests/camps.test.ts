import { describe, expect, it } from 'vitest';

import { campAt, campsOf, evenCamps, trailFraction } from '../src/features/climb/camps';

const LADDER = [0, 1500, 3000, 4500, 6000, 7500, 9000, 12000, 18000, 30000, 50000];

describe('camps', () => {
  it('spaces even camps up to the exact summit', () => {
    expect(evenCamps(1500, 9000)).toEqual([0, 1500, 3000, 4500, 6000, 7500, 9000]);
    expect(evenCamps(11666, 70000)).toEqual([0, 11666, 23332, 34998, 46664, 58330, 70000]);
  });

  it("uses the server's camps, or even ones when it sends none", () => {
    expect(campsOf({ camp_step: 1500, summit: 50000, camps: LADDER })).toBe(LADDER);
    expect(campsOf({ camp_step: 250, summit: 1500 })).toEqual([0, 250, 500, 750, 1000, 1250, 1500]);
  });

  it('finds the camp reached, capped at the summit', () => {
    expect(campAt(0, LADDER)).toBe(0);
    expect(campAt(8999, LADDER)).toBe(5);
    expect(campAt(9000, LADDER)).toBe(6);
    expect(campAt(17999, LADDER)).toBe(7);
    expect(campAt(99999, LADDER)).toBe(10);
  });

  it('places camps evenly on the trail however far apart their points are', () => {
    expect(trailFraction(0, LADDER)).toBe(0);
    expect(trailFraction(1500, LADDER)).toBeCloseTo(0.1);
    expect(trailFraction(9000, LADDER)).toBeCloseTo(0.6);
    expect(trailFraction(10500, LADDER)).toBeCloseTo(0.65);
    expect(trailFraction(40000, LADDER)).toBeCloseTo(0.95);
    expect(trailFraction(50000, LADDER)).toBe(1);
    expect(trailFraction(80000, LADDER)).toBe(1);
  });

  it('keeps an even climb linear', () => {
    expect(trailFraction(4500, evenCamps(1500, 9000))).toBeCloseTo(0.5);
  });
});
