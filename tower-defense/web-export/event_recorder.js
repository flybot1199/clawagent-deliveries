/* event_recorder.js — trajectory frame recorder.
 * Mirrors tower-defense/event_recorder.gd. Emits one JSON object per frame with
 * the five mandatory fields: frame, input, visible_action, result_state, ts_ms
 * plus provenance fields (scene_name, version_sha, seed) and the draw state.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.EventRecorder = factory();
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  function tsMsFor(frame, tickRateHz) {
    // Round-half-up integer conversion from frame index to milliseconds.
    return Math.floor((frame * 1000 + Math.floor(tickRateHz / 2)) / tickRateHz);
  }

  function buildVisibleAction(sceneName, state) {
    const fx = state.fx.length > 0 ? state.fx.join(',') : '-';
    return [
      'draw',
      'scene=' + sceneName,
      'wave=' + state.wave,
      'wave_state=' + state.wave_state,
      'base_hp=' + state.base_hp,
      'gold=' + state.gold,
      'score=' + state.score,
      'towers=' + state.towers.length,
      'enemies=' + state.enemies.length,
      'fx=' + fx
    ].join('|');
  }

  class EventRecorder {
    constructor() {
      this.events = [];
    }

    Record(frame, tickRateHz, input, visibleAction, resultState, sceneName, versionSha, seed, state) {
      const event = {
        frame: frame,
        ts_ms: tsMsFor(frame, tickRateHz),
        input: input,
        visible_action: visibleAction,
        result_state: resultState,
        scene_name: sceneName,
        version_sha: versionSha,
        seed: seed,
        state: state
      };
      this.events.push(event);
      return event;
    }

    ToJsonLines() {
      return this.events.map(function (e) { return JSON.stringify(e); }).join('\n') + '\n';
    }
  }

  return {
    EventRecorder: EventRecorder,
    tsMsFor: tsMsFor,
    buildVisibleAction: buildVisibleAction
  };
});
