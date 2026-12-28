/* wave_logic.js — deterministic wave rules shared by browser and Node builds.
 * Mirrors tower-defense/wave_logic.gd. All gameplay numbers come from
 * config/game_config.json; nothing is hard-coded here.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.WaveLogic = factory();
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  class WaveLogic {
    constructor(config) {
      this.config = config;
      this.maxWaves = config.max_waves;
    }

    /* 1-based wave index. Valid range is [1, max_waves].
     * Out-of-range calls end the session immediately:
     *   n > max_waves -> EndSession("victory")
     *   n < 1         -> EndSession("defeat")
     */
    SpawnWave(n, session) {
      if (n > this.maxWaves) {
        session.EndSession('victory');
        return false;
      }
      if (n < 1) {
        session.EndSession('defeat');
        return false;
      }
      session.beginWave(n);
      return true;
    }

    WaveEnemyCount(wave, sceneConfig) {
      return this.config.wave_base_enemies + sceneConfig.wave_enemy_growth * (wave - 1);
    }

    WaveBaseHp(wave) {
      return this.config.enemy_hp_base + this.config.enemy_hp_wave_growth * (wave - 1);
    }
  }

  return WaveLogic;
});
