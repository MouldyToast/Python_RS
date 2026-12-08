export function getPrimaryWidgetAction(entries) {
    return entries.find(({option, lowPriority}) => !lowPriority && option.trim().toLowerCase() !== "examine");
}
