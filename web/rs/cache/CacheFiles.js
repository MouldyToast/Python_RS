// Adapted from RSPSApp/tsps (BSD-2-Clause). See web/runelite/LICENSE-TSPS.
const CACHE_STORAGE_PREFIX = "osrs-typescript::cache::";
const IDB_CACHE_DB_NAME = "osrs-typescript::cache-fallback";
const IDB_CACHE_DB_VERSION = 1;
const IDB_CACHE_STORE = "entries";
const IDB_CACHE_NAME_INDEX = "byCacheName";
let idbDatabasePromise;
let idbInitializationFailureLogged = false;
function resolveCacheKey(cacheName) {
    return `${CACHE_STORAGE_PREFIX}${cacheName}`;
}
export function canUseCacheStorage() {
    return typeof globalThis.caches !== "undefined" && (typeof globalThis.location === "undefined" || /^https?:$/.test(globalThis.location.protocol));
}
export async function openCache(cacheName) {
    if (canUseCacheStorage()) {
        try {
            return await globalThis.caches.open(resolveCacheKey(cacheName));
        } catch {} // Use the same IndexedDB fallback as a browser without CacheStorage.
    }
    try {
        return await createIdbCache(cacheName);
    } catch (err) {
        if (!idbInitializationFailureLogged && typeof console !== "undefined" && console.warn) {
            console.warn("[storage] IndexedDB unavailable; cached RuneScape data will be re-downloaded each session.", err);
            idbInitializationFailureLogged = true;
        }
        return createMemoryCache(cacheName);
    }
}
function getIndexedDBFactory() {
    const factory = globalThis.indexedDB;
    return typeof factory === "undefined" ? undefined : factory;
}
function buildEntryKey(cacheName, requestUrl) {
    return `${cacheName}::${requestUrl}`;
}
function normalizeRequestUrl(request) {
    if (typeof request === "string") {
        return request;
    }
    const maybeRequest = request;
    if (maybeRequest && typeof maybeRequest.url === "string") {
        return maybeRequest.url;
    }
    return String(request);
}
function stripSearch(url) {
    const queryIndex = url.indexOf("?");
    return queryIndex >= 0 ? url.slice(0, queryIndex) : url;
}
function responseFromRecord(record) {
    const headers = new Headers(record.headers);
    const body = record.status === 204 || record.status === 205 || record.status === 304 ? null : record.body.slice(0);
    const response = new Response(body, {
        status: record.status,
        statusText: record.statusText,
        headers
    });
    try {
        Object.defineProperty(response, "url", {
            value: record.requestUrl,
            configurable: true
        });
    } catch {}
    return response;
}
async function buildStoredRecord(cacheName, requestUrl, response) {
    const headers = [];
    response.headers.forEach((value, key) => {
        headers.push([
            key,
            value
        ]);
    });
    const status = response.status;
    const statusText = response.statusText;
    const body = await response.blob();
    return {
        key: buildEntryKey(cacheName, requestUrl),
        cacheName,
        requestUrl,
        body,
        headers,
        status,
        statusText
    };
}
async function ensureIdbDatabase() {
    if (!idbDatabasePromise) {
        const factory = getIndexedDBFactory();
        if (!factory) {
            throw new Error("IndexedDB not supported");
        }
        idbDatabasePromise = new Promise((resolve, reject) => {
            const request = factory.open(IDB_CACHE_DB_NAME, IDB_CACHE_DB_VERSION);
            request.onupgradeneeded = () => {
                const db = request.result;
                let store;
                if (!db.objectStoreNames.contains(IDB_CACHE_STORE)) {
                    store = db.createObjectStore(IDB_CACHE_STORE, {
                        keyPath: "key"
                    });
                } else {
                    store = request.transaction.objectStore(IDB_CACHE_STORE);
                }
                if (!store.indexNames.contains(IDB_CACHE_NAME_INDEX)) {
                    store.createIndex(IDB_CACHE_NAME_INDEX, "cacheName", {
                        unique: false
                    });
                }
            };
            request.onsuccess = () => resolve(request.result);
            request.onerror = () => reject(request.error ?? new Error("Failed to open IndexedDB cache fallback"));
        }).catch((err) => {
            idbDatabasePromise = undefined;
            throw err;
        });
    }
    return idbDatabasePromise;
}
function idbGetEntry(db, key) {
    return new Promise((resolve, reject) => {
        const tx = db.transaction(IDB_CACHE_STORE, "readonly");
        const store = tx.objectStore(IDB_CACHE_STORE);
        const request = store.get(key);
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
    });
}
function idbPutEntry(db, entry) {
    return new Promise((resolve, reject) => {
        const tx = db.transaction(IDB_CACHE_STORE, "readwrite");
        const store = tx.objectStore(IDB_CACHE_STORE);
        const request = store.put(entry);
        let settled = false;
        const fail = (error) => {
            if (settled) {
                return;
            }
            settled = true;
            reject(error ?? new DOMException("IndexedDB put failed"));
        };
        request.onerror = () => fail(request.error);
        tx.onerror = () => fail(tx.error);
        tx.onabort = () => fail(tx.error);
        tx.oncomplete = () => {
            if (!settled) {
                settled = true;
                resolve();
            }
        };
    });
}
function idbDeleteEntry(db, key) {
    return new Promise((resolve, reject) => {
        const tx = db.transaction(IDB_CACHE_STORE, "readwrite");
        const store = tx.objectStore(IDB_CACHE_STORE);
        let existed = false;
        const fail = (error) => {
            reject(error ?? new DOMException("IndexedDB delete failed"));
        };
        const getRequest = store.get(key);
        let deleteRequest;
        getRequest.onsuccess = () => {
            existed = !!getRequest.result;
            if (existed) {
                deleteRequest = store.delete(key);
                deleteRequest.onerror = () => fail(deleteRequest.error);
            }
        };
        getRequest.onerror = () => fail(getRequest.error);
        tx.onerror = () => fail(tx.error);
        tx.onabort = () => fail(tx.error);
        tx.oncomplete = () => resolve(existed);
    });
}
function idbGetEntriesByPrefix(db, cacheName, prefix, ignoreSearch) {
    return new Promise((resolve, reject) => {
        const tx = db.transaction(IDB_CACHE_STORE, "readonly");
        const store = tx.objectStore(IDB_CACHE_STORE);
        let index;
        try {
            index = store.index(IDB_CACHE_NAME_INDEX);
        } catch (err) {
            reject(err);
            return;
        }
        const normalizedPrefix = ignoreSearch ? stripSearch(prefix) : prefix;
        const results = [];
        const request = index.openCursor(IDBKeyRange.only(cacheName));
        request.onsuccess = (event) => {
            const cursor = event.target.result;
            if (!cursor) {
                resolve(results);
                return;
            }
            const value = cursor.value;
            const candidate = ignoreSearch ? stripSearch(value.requestUrl) : value.requestUrl;
            if (candidate.startsWith(normalizedPrefix)) {
                results.push(value);
            }
            cursor.continue();
        };
        request.onerror = () => reject(request.error);
    });
}
function createMemoryCache(cacheName) {
    const store = new Map();
    return {
        async match(request, options) {
            const requestUrl = normalizeRequestUrl(request);
            if (options?.ignoreSearch) {
                const target = stripSearch(requestUrl);
                for (const entry of store.values()) {
                    if (stripSearch(entry.requestUrl) === target) {
                        return responseFromRecord(entry);
                    }
                }
                return undefined;
            }
            const entry = store.get(buildEntryKey(cacheName, requestUrl));
            return entry ? responseFromRecord(entry) : undefined;
        },
        async matchAll(request, options) {
            const requestUrl = normalizeRequestUrl(request);
            const ignore = options?.ignoreSearch === true;
            const prefix = ignore ? stripSearch(requestUrl) : requestUrl;
            const responses = [];
            for (const entry of store.values()) {
                const candidate = ignore ? stripSearch(entry.requestUrl) : entry.requestUrl;
                if (candidate.startsWith(prefix)) {
                    responses.push(responseFromRecord(entry));
                }
            }
            return responses;
        },
        async put(request, response) {
            const requestUrl = normalizeRequestUrl(request);
            const entry = await buildStoredRecord(cacheName, requestUrl, response);
            store.set(entry.key, entry);
        },
        async delete(request) {
            const requestUrl = normalizeRequestUrl(request);
            const key = buildEntryKey(cacheName, requestUrl);
            return store.delete(key);
        }
    };
}
async function createIdbCache(cacheName) {
    const db = await ensureIdbDatabase();
    let fallback;
    let failed = false;
    const ensureFallback = (error) => {
        if (!failed && typeof console !== "undefined" && console.warn) {
            console.warn(`[storage] Falling back to in-memory cache for ${cacheName}`, error);
        }
        failed = true;
        if (!fallback) {
            fallback = createMemoryCache(cacheName);
        }
        return fallback;
    };
    return {
        async match(request, options) {
            if (failed) {
                return fallback.match(request, options);
            }
            try {
                const requestUrl = normalizeRequestUrl(request);
                if (options?.ignoreSearch) {
                    const target = stripSearch(requestUrl);
                    const entries = await idbGetEntriesByPrefix(db, cacheName, requestUrl, true);
                    for (const entry of entries) {
                        if (stripSearch(entry.requestUrl) === target) {
                            return responseFromRecord(entry);
                        }
                    }
                    return undefined;
                }
                const entry = await idbGetEntry(db, buildEntryKey(cacheName, requestUrl));
                return entry ? responseFromRecord(entry) : undefined;
            } catch (err) {
                return ensureFallback(err).match(request, options);
            }
        },
        async matchAll(request, options) {
            if (failed) {
                return fallback.matchAll ? fallback.matchAll(request, options) : [];
            }
            try {
                const requestUrl = normalizeRequestUrl(request);
                const entries = await idbGetEntriesByPrefix(db, cacheName, requestUrl, options?.ignoreSearch === true);
                return entries.map((entry) => responseFromRecord(entry));
            } catch (err) {
                const fb = ensureFallback(err);
                return fb.matchAll ? fb.matchAll(request, options) : [];
            }
        },
        async put(request, response) {
            if (failed) {
                return fallback.put(request, response);
            }
            const requestUrl = normalizeRequestUrl(request);
            const entry = await buildStoredRecord(cacheName, requestUrl, response);
            try {
                await idbPutEntry(db, entry);
            } catch (err) {
                const fb = ensureFallback(err);
                const fallbackResponse = responseFromRecord(entry);
                await fb.put(requestUrl, fallbackResponse);
            }
        },
        async delete(request) {
            if (failed) {
                return fallback.delete(request);
            }
            const requestUrl = normalizeRequestUrl(request);
            try {
                return await idbDeleteEntry(db, buildEntryKey(cacheName, requestUrl));
            } catch (err) {
                return ensureFallback(err).delete(request);
            }
        }
    };
}
export class CacheFiles {
    static DAT2_FILE_NAME = "main_file_cache.dat2";
    static INDEX_FILE_PREFIX = "main_file_cache.idx";
    static META_FILE_NAME = "main_file_cache.idx255";
    constructor(files) {
        this.files = files;
    }
    static async fetchSingleIndex(baseUrl, indexId, shared, signal) {
        const response = await fetch(baseUrl + CacheFiles.INDEX_FILE_PREFIX + indexId, {
            signal
        });
        if (!response.ok) return null;
        const bytes = await response.arrayBuffer();
        if (!shared) return bytes;
        const sharedBytes = new SharedArrayBuffer(bytes.byteLength);
        new Uint8Array(sharedBytes).set(new Uint8Array(bytes));
        return sharedBytes;
    }
}
