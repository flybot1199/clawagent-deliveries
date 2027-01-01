/* Deterministic mulberry32 PRNG. Must match scripts/prng.py and scripts/prng.gd. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.DeepSpaceGuardPRNG = factory();
  }
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  function Mulberry32(seed) {
    this.state = seed >>> 0;
  }

  Mulberry32.prototype.nextFloat = function () {
    this.state = (this.state + 0x6D2B79F5) >>> 0;
    var a = this.state;
    var t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = ((t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t) >>> 0;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };

  return { Mulberry32: Mulberry32 };
});
