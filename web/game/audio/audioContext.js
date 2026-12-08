const pendingResumes = new WeakSet();

export function resumeAudioContextIfNeeded(context) {
    if (!["suspended", "interrupted"].includes(context.state) || pendingResumes.has(context)) return;
    pendingResumes.add(context);
    void context.resume().catch(() => {}).finally(() => pendingResumes.delete(context));
}
