// TSPS VertexBuffer.compressPriority maps the cache's twelve painter priorities to three GPU bits.
export function compressPriority(priority) {
    if (priority < 0) return 0;
    if (priority <= 3) return priority;
    if (priority <= 7) return 4 + ((priority - 4) >> 1);
    return 6 + ((priority - 8) >> 1);
}
