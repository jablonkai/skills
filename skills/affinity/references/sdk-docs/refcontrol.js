'use strict';

const { RefControlApi } = require('affinity:common');
const { HandleObject } = require('/handleobject.js');

class RefControl extends HandleObject {
    constructor(handle) {
        super(handle);
    }

    get [Symbol.toStringTag]() {
        return 'RefControl';
    }

    static create() {
        return new RefControl(RefControlApi.create());
    }

    ref() {
        RefControlApi.ref(this.handle);
    }

    unref() {
        RefControlApi.unref(this.handle);
    }

    get hasRef() {
        return RefControlApi.hasRef(this.handle);
    }

    cancel() {
        RefControlApi.cancel(this.handle);
    }

    get isCancelled() {
        return RefControlApi.isCancelled(this.handle);
    }
}

module.exports.RefControl = RefControl;
