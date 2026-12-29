import { readdir, stat, writeFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import path from 'node:path'

const QUALITY_STEPS = [82, 75, 68, 60, 52, 45]
const FITS = ['auto', 'cover', 'pad-blur']
const POSITIONS = ['center', 'top', 'bottom', 'left', 'right', 'attention', 'entropy']
// auto pads instead of cropping when a cover crop would discard more than this share of the image.
const AUTO_PAD_CROP_LOSS = 0.3

let _sharp
function loadSharp() {
  if (!_sharp) {
    try {
      const hostRequire = createRequire(path.join(process.cwd(), '__sentinel__'))
      _sharp = hostRequire('sharp')
    } catch {
      throw new Error(
        'sharp not found in the host repository. Install it with: npm install sharp'
      )
    }
  }
  return _sharp
}

/**
 * Parses an aspect ratio given as a decimal (`1.91`) or a pair (`16:9`, `1920:1005`).
 */
export function parseAspect(value) {
  const [w, h = '1'] = String(value).split(/[:/x]/)
  const ratio = Number(w) / Number(h)
  if (!Number.isFinite(ratio) || ratio <= 0) {
    throw new Error(`Invalid aspect ratio: ${value}`)
  }
  return ratio
}

/**
 * The target box height from an explicit height or an aspect ratio, or undefined
 * when neither is set and the height should follow the source.
 */
export function targetHeight({ width, height, aspect }) {
  if (height != null) return height
  if (aspect != null) return Math.round(width / parseAspect(aspect))
  return undefined
}

/**
 * The fit `auto` resolves to: crop when little of the image is lost, otherwise pad.
 */
export function resolveFit(fit, sourceRatio, boxRatio) {
  if (fit !== 'auto') return fit
  const cropLoss = 1 - Math.min(sourceRatio, boxRatio) / Math.max(sourceRatio, boxRatio)
  return cropLoss > AUTO_PAD_CROP_LOSS ? 'pad-blur' : 'cover'
}

async function orientedSize(sharp, sourcePath) {
  const { width, height, orientation } = await sharp(sourcePath).metadata()
  return orientation >= 5 ? { width: height, height: width } : { width, height }
}

async function padBlur(sharp, sourcePath, width, height) {
  const sigma = Math.max(8, Math.round(width / 25))
  const backdrop = await sharp(sourcePath)
    .rotate()
    .resize(width, height, { fit: 'cover' })
    .blur(sigma)
    .modulate({ brightness: 0.7, saturation: 0.8 })
    .toBuffer()
  const foreground = await sharp(sourcePath)
    .rotate()
    .resize(width, height, { fit: 'inside' })
    .toBuffer()
  const composed = await sharp(backdrop)
    .composite([{ input: foreground, gravity: 'centre' }])
    .toBuffer()
  return sharp(composed)
}

async function buildPipeline(sharp, sourcePath, { width, height, fit, position }) {
  if (height == null) {
    return { pipeline: sharp(sourcePath).rotate().resize({ width, withoutEnlargement: true }) }
  }
  const source = await orientedSize(sharp, sourcePath)
  const appliedFit = resolveFit(fit, source.width / source.height, width / height)
  if (appliedFit === 'pad-blur') {
    return { pipeline: await padBlur(sharp, sourcePath, width, height), fit: appliedFit }
  }
  const sharpPosition = position === 'center' ? 'centre' : position
  return {
    pipeline: sharp(sourcePath)
      .rotate()
      .resize(width, height, { fit: 'cover', position: sharpPosition }),
    fit: appliedFit,
  }
}

/**
 * Resizes a source image and writes it to the output directory.
 * With a height or aspect, fills that exact box by cropping or blur-padding.
 * For JPEG output, steps quality down (mozjpeg) until under maxBytes.
 */
export async function prepareImage(sourcePath, name, options = {}) {
  const {
    imageDir = 'public/images',
    width = 600,
    maxBytes = 100 * 1024,
    format = 'jpeg',
    fit = 'auto',
    position = 'center',
  } = options
  const height = targetHeight({ width, height: options.height, aspect: options.aspect })

  if (!FITS.includes(fit)) throw new Error(`Invalid --fit: ${fit} (use ${FITS.join('|')})`)
  if (!POSITIONS.includes(position)) {
    throw new Error(`Invalid --position: ${position} (use ${POSITIONS.join('|')})`)
  }

  const sharp = loadSharp()

  const ext =
    format === 'jpeg'
      ? '.jpg'
      : path.extname(sourcePath).toLowerCase() || '.jpg'
  const baseName = /\.(jpe?g|png|gif|webp)$/i.test(name) ? name : `${name}${ext}`
  const outPath = path.join(imageDir, baseName)

  const { pipeline, fit: appliedFit } = await buildPipeline(sharp, sourcePath, {
    width,
    height,
    fit,
    position,
  })

  if (format === 'jpeg') {
    for (const quality of QUALITY_STEPS) {
      const buffer = await pipeline.clone().jpeg({ quality, mozjpeg: true }).toBuffer()
      if (buffer.length <= maxBytes) {
        await writeFile(outPath, buffer)
        const { width: w, height: h } = await sharp(buffer).metadata()
        return { outPath, bytes: buffer.length, width: w, height: h, quality, fit: appliedFit }
      }
    }
    throw new Error(
      `Could not compress ${sourcePath} under ${maxBytes} bytes at minimum quality ${QUALITY_STEPS.at(-1)}`
    )
  }

  const buffer = await pipeline.toBuffer()
  await writeFile(outPath, buffer)
  const { width: w, height: h } = await sharp(buffer).metadata()
  return { outPath, bytes: buffer.length, width: w, height: h, fit: appliedFit }
}

function checkShape({ imgWidth, imgHeight, height, aspect, widthMode }) {
  if (height != null) {
    const ok = widthMode === 'exact' ? imgHeight === height : imgHeight >= height
    const expected = widthMode === 'exact' ? `exactly ${height}px` : `at least ${height}px`
    return ok ? undefined : `height is ${imgHeight}px (expected ${expected})`
  }
  if (aspect != null) {
    const expectedHeight = Math.round(imgWidth / parseAspect(aspect))
    return Math.abs(imgHeight - expectedHeight) <= 1
      ? undefined
      : `shape is ${imgWidth}x${imgHeight} (expected ${aspect}, ${imgWidth}x${expectedHeight})`
  }
  return undefined
}

/**
 * Validates every image in imageDir against the size, width and optional
 * height or aspect rules. Returns an array of finding objects; empty means all comply.
 */
export async function checkImages(options = {}) {
  const {
    imageDir = 'public/images',
    width = 600,
    maxBytes = 100 * 1024,
    widthMode = 'exact',
    height,
    aspect,
  } = options

  const sharp = loadSharp()
  const findings = []

  for (const entry of await readdir(imageDir, { withFileTypes: true })) {
    if (!entry.isFile() || !/\.(jpe?g|png|gif|webp)$/i.test(entry.name)) {
      continue
    }
    const filePath = path.join(imageDir, entry.name)
    const { size } = await stat(filePath)
    const { width: imgWidth, height: imgHeight } = await sharp(filePath).metadata()

    const widthOk = widthMode === 'exact' ? imgWidth === width : imgWidth >= width
    if (!widthOk) {
      const expected = widthMode === 'exact' ? `exactly ${width}px` : `at least ${width}px`
      findings.push({
        type: 'Drifted',
        file: entry.name,
        issue: `width is ${imgWidth}px (expected ${expected})`,
      })
    }

    const shapeIssue = checkShape({ imgWidth, imgHeight, height, aspect, widthMode })
    if (shapeIssue) {
      findings.push({ type: 'Drifted', file: entry.name, issue: shapeIssue })
    }

    if (size > maxBytes) {
      findings.push({
        type: 'Drifted',
        file: entry.name,
        issue: `size is ${Math.round(size / 1024)} KB (limit: ${Math.round(maxBytes / 1024)} KB)`,
      })
    }
  }
  return findings
}
