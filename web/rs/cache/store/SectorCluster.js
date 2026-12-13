// Adapted from RSPSApp/tsps (BSD-2-Clause). See web/runelite/LICENSE-TSPS.
export class SectorCluster {
    size;
    sector;
    static SIZE = 6;
    static decode(buffer) {
        const size = buffer.readMedium();
        const sector = buffer.readMedium();
        return new SectorCluster(size, sector);
    }
    constructor(size, sector) {
        this.size = size;
        this.sector = sector;
    }
}
