// Adapted from RSPSApp/tsps (BSD-2-Clause). See web/runelite/LICENSE-TSPS.
export class Sector {
    static HEADER_SIZE = 8;
    static DATA_SIZE = 512;
    static EXTENDED_HEADER_SIZE = 10;
    static EXTENDED_DATA_SIZE = 510;
    static SIZE = Sector.HEADER_SIZE + Sector.DATA_SIZE;
    indexId;
    archiveId;
    chunk;
    nextSector;
    data;
    static decode(sector, buffer, dataSize = Sector.DATA_SIZE) {
        sector.archiveId = buffer.readUnsignedShort();
        sector.chunk = buffer.readUnsignedShort();
        sector.nextSector = buffer.readMedium();
        sector.indexId = buffer.readUnsignedByte();
        sector.data = buffer.readUnsignedBytes(dataSize);
        return sector;
    }
    static decodeExtended(sector, buffer, dataSize = Sector.EXTENDED_DATA_SIZE) {
        sector.archiveId = buffer.readInt();
        sector.chunk = buffer.readUnsignedShort();
        sector.nextSector = buffer.readMedium();
        sector.indexId = buffer.readUnsignedByte();
        sector.data = buffer.readUnsignedBytes(dataSize);
        return sector;
    }
}
