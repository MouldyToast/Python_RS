// TSPS UnsupportedOps consumes seq_prefetch without issuing an asset request.
export function registerUnsupportedOps(handlers) {
    handlers.set(3189, ctx => { ctx.popInt(); });
}
