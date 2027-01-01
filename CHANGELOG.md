# Changelog

## [1.6.0](https://github.com/richwklein/skills/compare/v1.5.2...v1.6.0) (2027-01-01)


### Features

* **prepare-image:** add height, aspect, fit and position options ([#68](https://github.com/richwklein/skills/issues/68)) ([b5714e1](https://github.com/richwklein/skills/commit/b5714e157813ec6736adbf061ae7e3ae02aeb5f7))
* **repo-template-audit:** detect and apply immutable releases setting ([#65](https://github.com/richwklein/skills/issues/65)) ([fc5045a](https://github.com/richwklein/skills/commit/fc5045ab432adbed3fe0b403e7d3fdd5cd046e4c))


### Miscellaneous Chores

* **deps:** refresh lockfile ([#61](https://github.com/richwklein/skills/issues/61)) ([7538718](https://github.com/richwklein/skills/commit/7538718678a0ffc4c19608ed61553516d09c9c40))
* **deps:** refresh lockfile ([#67](https://github.com/richwklein/skills/issues/67)) ([078fab0](https://github.com/richwklein/skills/commit/078fab0fb5284d72f6ea05684c152c3bfdf0b2ee))
* **deps:** refresh tooling and package discovery ([#56](https://github.com/richwklein/skills/issues/56)) ([983131d](https://github.com/richwklein/skills/commit/983131d66c8cb250ec09144d5e4efe37801bb26d))

## [1.5.2](https://github.com/richwklein/skills/compare/v1.5.1...v1.5.2) (2026-09-05)


### Bug Fixes

* **repo-template-audit:** scope schema checks to the template's file tree ([#46](https://github.com/richwklein/skills/issues/46)) ([0c764d7](https://github.com/richwklein/skills/commit/0c764d7b278f3c48aaafa7ec0bd29f1e4fab724f))

## [1.5.1](https://github.com/richwklein/skills/compare/v1.5.0...v1.5.1) (2026-08-30)


### Bug Fixes

* recommend Goodreads series books in reading order ([#43](https://github.com/richwklein/skills/issues/43)) ([661a0f3](https://github.com/richwklein/skills/commit/661a0f36f2e76974cd7a8abb9ad8ae5e8a5d5b17))

## [1.5.0](https://github.com/richwklein/skills/compare/v1.4.0...v1.5.0) (2026-08-30)


### Features

* add goodreads-next-book skill ([#40](https://github.com/richwklein/skills/issues/40)) ([df39090](https://github.com/richwklein/skills/commit/df39090262f2822eab797278e05f66c13b26732b))

## [1.4.0](https://github.com/richwklein/skills/compare/v1.3.0...v1.4.0) (2026-07-31)


### Features

* **repo-template-audit:** content-compare release-please-config.json ([#32](https://github.com/richwklein/skills/issues/32)) ([210691a](https://github.com/richwklein/skills/commit/210691ad35a01df0d719b63c6e676412251a571c))


### Miscellaneous Chores

* **audit:** sync files with template ([#37](https://github.com/richwklein/skills/issues/37)) ([aede6f2](https://github.com/richwklein/skills/commit/aede6f2e11631fd37a412f0fa82a901d9d0e2b29))

## [1.3.0](https://github.com/richwklein/skills/compare/v1.2.0...v1.3.0) (2026-07-19)


### Features

* **repo-template-audit:** detect label drift against template repo ([#31](https://github.com/richwklein/skills/issues/31)) ([24569af](https://github.com/richwklein/skills/commit/24569af39c587e4a43bd0cdabcbb8f4edd599c38))
* **repo-template-audit:** invoke scripts via PATH shims ([#28](https://github.com/richwklein/skills/issues/28)) ([7fc7cac](https://github.com/richwklein/skills/commit/7fc7cac3aa0dee2c62fef2111281f0fb0a663a10))

## [1.2.0](https://github.com/richwklein/skills/compare/v1.1.0...v1.2.0) (2026-07-12)


### Features

* **repo-template-audit:** favor adopting template changes over assuming removal ([#26](https://github.com/richwklein/skills/issues/26)) ([abbd1c8](https://github.com/richwklein/skills/commit/abbd1c831fdf70c78e818d7ec123572627fdc918))

## [1.1.0](https://github.com/richwklein/skills/compare/v1.0.1...v1.1.0) (2026-07-11)


### Features

* **github:** adopt template PR labeler workflow and PR templates ([#22](https://github.com/richwklein/skills/issues/22)) ([9506449](https://github.com/richwklein/skills/commit/9506449bc1b5d757a41c21151d7232fd376cb68b))
* **prepare-image:** add skill with preview-and-confirm convention ([#25](https://github.com/richwklein/skills/issues/25)) ([2abc768](https://github.com/richwklein/skills/commit/2abc7683e3bc29e46ebe10cb54b0c3fd2f825894))
* **repo-template-audit:** require section-by-section walkthrough with explicit pauses ([#21](https://github.com/richwklein/skills/issues/21)) ([81c7cc3](https://github.com/richwklein/skills/commit/81c7cc3676bcb7543fc061a68ecd50eb617159a3))


### Bug Fixes

* **repo-template-audit:** add per-file drift classification heuristics ([#17](https://github.com/richwklein/skills/issues/17)) ([e24a595](https://github.com/richwklein/skills/commit/e24a595ba97924a09486da64b2b0d219e3168123))

## [1.0.1](https://github.com/richwklein/skills/compare/v1.0.0...v1.0.1) (2026-05-29)


### Bug Fixes

* **repo-template-audit:** give actionable error when run from bare repo root ([#11](https://github.com/richwklein/skills/issues/11)) ([8646ef8](https://github.com/richwklein/skills/commit/8646ef89b33c19490f4c59a803be359da5fa4e44))

## 1.0.0 (2026-05-28)


### Features

* add repo-template-audit skill with tree-walk and live settings comparison ([02807ef](https://github.com/richwklein/skills/commit/02807ef8904893343c680810d0e2260fb5ad48dc))
* **repo-template-audit:** add --apply mode ([#3](https://github.com/richwklein/skills/issues/3)) ([433621e](https://github.com/richwklein/skills/commit/433621ea0fa2856d958fb005ff4774458f69739b))


### Bug Fixes

* **release:** reset manifest and align tag format ([#8](https://github.com/richwklein/skills/issues/8)) ([f110296](https://github.com/richwklein/skills/commit/f110296ac1304cec18c11c9a93fc1a02f77bb865))
