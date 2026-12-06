/**
 * The points at each camp, from Rookie (0) up to the summit. The camps sit evenly along the
 * trail however many points apart they are, so a marker's place is read between the two camps
 * around it.
 */
export type Camps = readonly number[];

/** `summit / step + 1` camps, evenly apart, ending exactly at the summit. */
export function evenCamps(step: number, summit: number): number[] {
  const last = Math.max(1, Math.round(summit / step));
  return Array.from({ length: last + 1 }, (_, i) => (i === last ? summit : i * step));
}

/** The climb's camps, or even ones from a server that predates `camps`. */
export function campsOf(climb: { camp_step: number; summit: number; camps?: number[] }): Camps {
  return climb.camps?.length ? climb.camps : evenCamps(climb.camp_step, climb.summit);
}

/** The camp reached with these points (0 = Rookie), capped at the summit. */
export function campAt(points: number, camps: Camps): number {
  let camp = 0;
  while (camp < camps.length - 1 && points >= (camps[camp + 1] ?? Infinity)) camp += 1;
  return camp;
}

/** Where these points sit on the trail: 0 at Rookie, 1 at the summit. */
export function trailFraction(points: number, camps: Camps): number {
  const last = camps.length - 1;
  if (last < 1 || points <= 0) return 0;
  const camp = campAt(points, camps);
  if (camp >= last) return 1;
  const from = camps[camp] ?? 0;
  const to = camps[camp + 1] ?? from;
  return (camp + (points - from) / Math.max(1, to - from)) / last;
}
