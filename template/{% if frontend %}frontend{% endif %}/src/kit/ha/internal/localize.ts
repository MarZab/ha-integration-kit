// In place of Home Assistant's common/translations/localize.ts (frontend 20261230.0) for the kit's
// copies of its elements: the type of Home Assistant's translation function, without its list of
// keys. From ha-integration-kit; do not edit, `mise run kit:update` replaces frontend/src/kit/.
export type LocalizeFunc = (key: string, ...args: any[]) => string;
