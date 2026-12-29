// The settings page and what it changes. Kept with the data for the same reason as look.js.
import { h } from './ui.js';
import * as api from './api.js';
import * as shopping from './shopping.js';

export class Settings {
  constructor(app) { this.app = app; }
  start(saved) {}
  view() {
    return [h('h1', {}, 'Settings'), ...this.app.skin.appearance(), shopping.priceSettings(), this.app.panel.backup(),
      h('p', { class: 'muted', id: 'version' }, `App version ${api.store.state.version.replace(/\.0$/, '')}`)];
  }
}
