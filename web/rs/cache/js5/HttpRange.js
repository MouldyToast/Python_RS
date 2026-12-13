// Adapted from RSPSApp/tsps (BSD-2-Clause). See web/runelite/LICENSE-TSPS.
const CONTENT_RANGE_PATTERN = /^bytes\s+(\d+)-(\d+)\/(\d+|\*)$/i;
export function parseContentRange(value) {
    const match = value?.trim().match(CONTENT_RANGE_PATTERN);
    if (!match) {
        return undefined;
    }
    const start = Number(match[1]);
    const endInclusive = Number(match[2]);
    const total = match[3] === "*" ? undefined : Number(match[3]);
    if (!Number.isSafeInteger(start) || !Number.isSafeInteger(endInclusive) || start < 0 || endInclusive < start || total !== undefined && (!Number.isSafeInteger(total) || total <= 0 || endInclusive >= total)) {
        return undefined;
    }
    return {
        start,
        endExclusive: endInclusive + 1,
        total
    };
}
export function validatePartialContentResponse(response, expectedStart, expectedEndExclusive, resource, total, etag) {
    if (response.status !== 206) {
        throw new Error(`Expected HTTP 206 for ${resource}, received ${response.status}`);
    }
    const range = parseContentRange(response.headers.get("Content-Range"));
    if (!range) {
        throw new Error(`Invalid Content-Range for ${resource}`);
    }
    if (range.start !== expectedStart || range.endExclusive !== expectedEndExclusive) {
        throw new Error(`Unexpected Content-Range for ${resource}: requested ${expectedStart}-${expectedEndExclusive - 1}, ` + `received ${range.start}-${range.endExclusive - 1}`);
    }
    if ((total !== undefined && range.total !== total) || (etag && response.headers.get("ETag") !== etag)) {
        throw new Error(`Cache file changed while reading ${resource}`);
    }
    return range;
}
