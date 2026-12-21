'use strict';

const { HttpRequestApi, HttpRequestResult, HttpResponseApi, HttpStatusCode, RequestMethod } = require('affinity:network');
const { Buffer } = require('/buffer.js');
const { HandleObject } = require('/handleobject.js');

const encodingsByCharset = new Map([
    ['utf-8', 'utf8'],
    ['utf8', 'utf8'],
    ['utf-16', 'utf16le'],
    ['utf-16le', 'utf16le'],
    ['iso-8859-1', 'latin1'],
    ['latin1', 'latin1'],
    ['us-ascii', 'ascii'],
]);

class HttpRequest extends HandleObject {
    constructor(handle) {
        super(handle);
    }

    get [Symbol.toStringTag]() {
        return 'HttpRequest';
    }

    setTimeoutInSec(timeoutSec) {
        return HttpRequestApi.setTimeoutInSec(this.handle, timeoutSec);
    }
    
    setSuppressUserAgentHeader(suppress) {
        return HttpRequestApi.setSuppressUserAgentHeader(this.handle, suppress);
    }
    
    setEncodeHeaderValuesAsRfc2047(encodeAs2047) {
        return HttpRequestApi.setEncodeHeaderValuesAsRfc2047(this.handle, encodeAs2047);
    }
    
    setUseExpensiveNetwork(useExpensive) {
        return HttpRequestApi.setUseExpensiveNetwork(this.handle, useExpensive);
    }
    
    setUseConstrainedNetwork(useConstrained) {
        return HttpRequestApi.setUseConstrainedNetwork(this.handle, useConstrained);
    }
    
    /**
    * @deprecated This function is no longer in use
    */
    setAvoidChunkedTransferEncoding(avoid) {
        console.warn("Using deprecated HttpRequest.setAvoidChunkedTransferEncoding() function. This no longer does anything.");
    }
    
    setHeaderValue(headerKey, headerVal) {
        return HttpRequestApi.setHeaderValue(this.handle, headerKey, headerVal);
    }
    
    getHeaderValue(headerKey) {
        return HttpRequestApi.getHeaderValue(this.handle, headerKey);
    }

    do() {
        var result = HttpRequestApi.do(this.handle);
        result.response = result.response ? new HttpResponse(result.response) : null;
        return result;
    }

    doAsync(callback) {
        if (typeof callback === 'function') {
            function wrapped(err, result) {
                if (result)
                    result.response = result.response ? new HttpResponse(result.response) : null;
                callback(err, result);
            }
            return HttpRequestApi.doAsync(this.handle, wrapped);
        }
        return HttpRequestApi.doAsync(this.handle, callback);
    }
    
    static create(url, method) {
        return new HttpRequest(HttpRequestApi.create(url, method));
    }
}

class HttpResponse extends HandleObject {
    constructor(handle) {
        super(handle);
    }

    get [Symbol.toStringTag]() {
        return 'HttpResponse';
    }
    
    get statusCode() {
        return HttpResponseApi.getStatusCode(this.handle);
    }

    get isSuccess() {
        return HttpResponseApi.getIsSuccess(this.handle);
    }

    getHeaderValue(headerKey) {
        return HttpResponseApi.getHeaderValue(this.handle, headerKey);
    }

    get contentSize() {
        return HttpResponseApi.getContentSize(this.handle);
    }

    getContentBytes() {
        return new Buffer(HttpResponseApi.getContent(this.handle));
    }

    get contentCharset() {
        return HttpResponseApi.getContentCharset(this.handle);
    }

    getContentString(encoding = 'utf8') {
        if (encoding === 'charset') {
            const charset = this.contentCharset;
            encoding = charset === null ? 'utf8' : encodingsByCharset.get(charset);
            if (encoding === undefined)
                throw new RangeError(`unsupported charset "${charset}"`);
        }
        return this.getContentBytes().toString(encoding);
    }

    readContent(buffer, offset = 0, length = buffer.byteLength - offset, position = 0) {
        return HttpResponseApi.readContent(this.handle, buffer instanceof Buffer ? buffer.handle : buffer, offset, length, position);
    }

    /**
    * @deprecated Use getContentString()
    */
    get content() {
        console.warn("Using deprecated get content() property. Use getContentString() instead.");
        return this.getContentString();
    }
}

module.exports.HttpRequest = HttpRequest;
module.exports.HttpRequestResult = HttpRequestResult;
module.exports.HttpResponse = HttpResponse;
module.exports.RequestMethod = RequestMethod;
module.exports.HttpStatusCode = HttpStatusCode;
