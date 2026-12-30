export function distance(legs) {
  if (legs == null) return "Unknown";
  const metres = legs.reduce((total, leg) => total + leg, 0);
  return `${Math.floor((metres + 500) / 1000)} km`;
}
