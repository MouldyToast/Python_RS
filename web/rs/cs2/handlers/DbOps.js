// Cache-backed DB operations adapted from TSPS 50f1ef12f.
import { Opcodes } from "../Opcodes.js";
import { isStringType } from "../../config/db/ScriptVarType.js";

const tableOf = field => (field >>> 12) & 65535;
const columnOf = field => (field >>> 4) & 127;

export function registerDbOps(handlers) {
    const find = ctx => {
        const isString = ctx.popInt() === 2;
        const query = isString ? ctx.popString() : ctx.popInt();
        const field = ctx.popInt();
        const table = tableOf(field), column = columnOf(field), element = field & 15;
        const db = ctx.context.dbRepository;
        ctx.dbRows = [];
        ctx.dbIndex = 0;
        for (const id of db.getRows(table)?.keys() ?? []) {
            const entry = db.getColumn(table, column, id);
            if (!entry) continue;
            const match = element === 0 ? entry.values.includes(query) :
                entry.values.some((value, index) => index % entry.types.length === element - 1 && value === query);
            if (match) ctx.dbRows.push(id);
        }
    };

    handlers.set(Opcodes.DB_FIND, find);
    handlers.set(Opcodes.DB_FIND_WITH_COUNT, ctx => {
        find(ctx);
        ctx.pushInt(ctx.dbRows.length);
    });
    handlers.set(Opcodes.DB_FINDNEXT, ctx => ctx.pushInt(ctx.dbRows?.[ctx.dbIndex++] ?? -1));
    handlers.set(Opcodes.DB_FINDALL_WITH_COUNT, ctx => {
        const table = ctx.popInt();
        ctx.dbRows = [...(ctx.context.dbRepository.getRows(table)?.keys() ?? [])];
        ctx.dbIndex = 0;
        ctx.pushInt(ctx.dbRows.length);
    });
    handlers.set(Opcodes.DB_GETROW, ctx => {
        const index = ctx.popInt();
        ctx.pushInt(ctx.dbRows?.[index] ?? -1);
    });
    handlers.set(Opcodes.DB_GETROWTABLE, ctx => {
        const row = ctx.popInt();
        ctx.pushInt(ctx.context.dbRepository.rowsById.get(row)?.tableId ?? -1);
    });
    handlers.set(Opcodes.DB_GETFIELDCOUNT, ctx => {
        const field = ctx.popInt(), row = ctx.popInt();
        const column = ctx.context.dbRepository.getColumn(tableOf(field), columnOf(field), row);
        ctx.pushInt(column?.types.length ? column.values.length / column.types.length : 0);
    });
    handlers.set(Opcodes.DB_GETFIELD, ctx => {
        const index = ctx.popInt(), field = ctx.popInt(), row = ctx.popInt();
        const element = field & 15;
        const column = ctx.context.dbRepository.getColumn(tableOf(field), columnOf(field), row);
        if (!column) {
            ctx.pushInt(0);
            return;
        }
        const {types, values} = column;
        if (index < 0 || element > types.length || (values.length && index * types.length >= values.length)) {
            throw new RangeError("Invalid DB field index");
        }
        for (let i = 0; i < types.length; i++) {
            if (element && element !== i + 1) continue;
            const value = values[index * types.length + i];
            if (isStringType(types[i])) ctx.pushString(value ?? "");
            else ctx.pushInt(value ?? (types[i] === 0 || types[i] === 1 ? 0 : -1));
        }
    });
}
