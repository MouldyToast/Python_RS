export function addHitSplatOsrs(state, hit, cycle) {
    if (state.hits.every(entry => !entry || entry.end <= cycle)) state.cursor = 0;
    for (let i = 0; i < state.hits.length; i++) {
        const slot = state.cursor;
        state.cursor = (slot + 1) % state.hits.length;
        if (state.hits[slot]?.end > cycle) continue;
        const start = cycle + hit.delayCycles;
        state.hits[slot] = {...hit, start, end: start + (hit.type === 1 ? 150 : 50)};
        break;
    }
}
