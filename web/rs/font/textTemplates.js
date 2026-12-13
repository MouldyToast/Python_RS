// Revision 243 cache strings also declare boolean values and select text branches.
// Like TSPS textTemplates, expand them before measuring or drawing bitmap text.
export function resolveTextTemplates(text) {
    if (!text.includes("<bool_") && !text.includes("<cond,")) return text;
    const flags = new Map();
    const source = text.replace(/<(bool_[a-z0-9_]+)=([01])>/g, (_, name, value) => {
        flags.set(name, value === "1");
        return "";
    });
    return resolveConditions(source, flags);
}

function resolveConditions(source, flags) {
    let result = "";
    let start = 0;
    for (let i = source.indexOf("<cond,"); i !== -1; i = source.indexOf("<cond,", start)) {
        const condition = readCondition(source, i + 6);
        if (!condition) break;
        result += source.slice(start, i);
        const {test, whenTrue, whenFalse, end} = condition;
        const negated = test.startsWith("!");
        const name = negated ? test.slice(1) : test;
        if (flags.has(name)) {
            const branch = flags.get(name) !== negated ? whenTrue : whenFalse;
            result += resolveConditions(branch, flags);
        }
        start = end + 1;
    }
    return result + source.slice(start);
}

function readCondition(text, start) {
    let depth = 0;
    let testEnd = -1;
    let trueEnd = -1;
    for (let i = start; i < text.length; i++) {
        switch (text[i]) {
            case "<":
                depth++;
                break;
            case ">":
                if (depth > 0) {
                    depth--;
                    break;
                }
                if (trueEnd === -1) return;
                return {
                    test: text.slice(start, testEnd),
                    whenTrue: text.slice(testEnd + 1, trueEnd),
                    whenFalse: text.slice(trueEnd + 1, i),
                    end: i,
                };
            case ",":
                if (depth !== 0) break;
                if (testEnd === -1) testEnd = i;
                else if (trueEnd === -1) trueEnd = i;
                break;
        }
    }
}
