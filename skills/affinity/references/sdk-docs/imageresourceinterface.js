'use strict';

const { FileType, ImagePlacement, ImageResourceInterfaceApi } = require('affinity:dom');
const { RasterFormat } = require('affinity:raster');
const { HandleObject} = require('/handleobject.js');
const { createTypedRasterObject } = require('/rasterobject.js');

// cyclics:
const NodesModule = require('/nodes.js');

class ImageResourceInterface extends HandleObject {
    constructor(handle) {
        super(handle);
    }

    get [Symbol.toStringTag]() {
        return 'ImageResourceInterface';
    }
    
    get imageFilePath() {
        return ImageResourceInterfaceApi.getImageFilePath(this.handle);
    }
    
    getImageFileSize(asBigInt) {
        return ImageResourceInterfaceApi.getImageFileSize(this.handle, asBigInt);
    }

    get imageFileSize() {
        return this.getImageFileSize();
    }
    
    getModifiedTime(asBigInt) {
        return ImageResourceInterfaceApi.getModifiedTime(this.handle, asBigInt);
    }

    get modifiedTime() {
        return this.getModifiedTime();
    }
    
    get fileType() {
        return ImageResourceInterfaceApi.getFileType(this.handle);
    }
    
    get fileTypeName() {
        return ImageResourceInterfaceApi.getFileTypeName(this.handle);
    }
    
    get page() {
        return ImageResourceInterfaceApi.getPage(this.handle);
    }
    
    get artboard() {
        return ImageResourceInterfaceApi.getArtboard(this.handle);
    }
    
    get isOnArtboard() {
        return ImageResourceInterfaceApi.isOnArtboard(this.handle);
    }
    
    get originalDPI() {
        return ImageResourceInterfaceApi.getOriginalDPI(this.handle);
    }
    
    get iccProfile() {
        return ImageResourceInterfaceApi.getICCProfile(this.handle);
    }
    
    get placedSize() {
        return ImageResourceInterfaceApi.getPlacedSize(this.handle);
    }
    
    get originalSize() {
        return ImageResourceInterfaceApi.getOriginalSize(this.handle);
    }
    
    getColourFormat(allowRemote) {
        return ImageResourceInterfaceApi.getColourFormat(this.handle, allowRemote);
    }
    
    get imagePlacement() {
        return ImageResourceInterfaceApi.getImagePlacement(this.handle);
    }
    
    get masterPage() {
        return ImageResourceInterfaceApi.getMasterPage(this.handle);
    }
    
    getSmallThumbnail() {
        return createTypedRasterObject(ImageResourceInterfaceApi.getSmallThumbnail(this.handle));
    }
    
    getLargeThumbnail() {
        return createTypedRasterObject(ImageResourceInterfaceApi.getLargeThumbnail(this.handle));
    }
    
    get resourceNode() {
        return NodesModule.createTypedNode(ImageResourceInterfaceApi.getResourceNode(this.handle));
    }
    
    get canEditOriginalImage() {
        return ImageResourceInterfaceApi.canEditOriginalImage(this.handle);
    }
    
    
    createFileTypeName() {
        return ImageResourceInterfaceApi.createFileTypeName(this.handle);
    }
    
    /**
    * @deprecated This function is no longer in use
    */
    saveOriginalFile(filename) {
        console.warn("Using deprecated ImageResourceInterface.saveOriginalFile() function. This no longer does anything.");
        return '';
    }

    get node() {
        return NodesModule.createTypedNode(ImageResourceInterfaceApi.getNode(this.handle));
    }
}

module.exports.FileType = FileType;
module.exports.ImagePlacement = ImagePlacement;
module.exports.ImageResourceInterface = ImageResourceInterface;
module.exports.RasterFormat = RasterFormat;
