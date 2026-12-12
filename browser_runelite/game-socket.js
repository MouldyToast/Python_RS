function browserGameSocket(fileData) {
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    const socket = new WebSocket(protocol + "//" + location.hostname + ":8038/game");
    socket.binaryType = "arraybuffer";
    const ready = new Promise(resolve => {
        socket.addEventListener("open", () => resolve(0), {once:true});
        socket.addEventListener("close", () => resolve(-1), {once:true});
    });
    let signal;
    const canRead = () => {
        if (fileData.currData === null || fileData.chunks.length || (fileData.currData && fileData.currPos < fileData.currData.length)) {
            return Promise.resolve(0);
        }
        return signal ??= Promise.withResolvers();
    };
    const push = chunk => {
        fileData.chunks.push(chunk);
        if (signal) {
            signal.resolve(0);
            signal = undefined;
        }
        if (fileData.blockedThread) {
            const notify = fileData.blockedThread;
            fileData.blockedThread = null;
            notify();
        }
    };
    socket.addEventListener("message", event => push(new Uint8Array(event.data)));
    let ended = false;
    const finish = () => {
        if (!ended) {
            ended = true;
            push("cjRemoteError");
        }
    };
    const close = () => {
        finish();
        socket.close();
        return 0;
    };
    socket.addEventListener("close", finish);
    fileData.mount = {
        ...HttpSocketInodeOps,
        close: (_file, cb) => {
            return cb(close());
        },
        writeAsync: (_file, _fileOffset, buffer, offset, length, cb) => {
            if (socket.readyState !== WebSocket.OPEN) return cb(-1);
            socket.send(buffer.slice(offset, offset + length));
            return cb(length);
        },
    };
    fileData.net = {
        ...HttpSocketNetOps,
        canWrite: () => ready,
        shutdown: close,
        canRead: () => {
            const pending = canRead();
            return pending.promise ?? pending;
        },
        readAvailable: () => {
            let count = fileData.currData ? fileData.currData.length - fileData.currPos : 0;
            for (const chunk of fileData.chunks) {
                if (chunk instanceof Uint8Array) count += chunk.length;
            }
            return count;
        },
    };
    return 0;
}
