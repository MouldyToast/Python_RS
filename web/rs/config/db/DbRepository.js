// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { ByteBuffer } from "../../io/ByteBuffer.js";
import { loadDbRow } from "./DbRowLoader.js";
import { loadDbTable } from "./DbTableLoader.js";

export class DbRepository {
    static async load(index) {
        const [rows, tables] = await Promise.all([index.getArchive(38), index.getArchive(39)]);
        return new DbRepository(rows, tables);
    }

    constructor(rowFiles, tableFiles) {
        this.tables = new Map();
        this.rowsByTable = new Map();
        this.rowsById = new Map();
        for (const [id, file] of tableFiles) this.tables.set(id, loadDbTable(id, new ByteBuffer(file)));
        for (const [id, file] of rowFiles) {
            const row = loadDbRow(id, new ByteBuffer(file));
            let rows = this.rowsByTable.get(row.tableId);
            if (!rows) this.rowsByTable.set(row.tableId, rows = new Map());
            rows.set(id, row);
            this.rowsById.set(id, row);
        }
    }

    getRows(table) {
        return this.rowsByTable.get(table);
    }

    getColumn(table, column, row) {
        const value = this.getRows(table)?.get(row)?.columns.get(column);
        return value?.values.length ? value : this.tables.get(table)?.get(column);
    }
}
