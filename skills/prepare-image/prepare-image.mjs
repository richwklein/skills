#!/usr/bin/env node
import { prepareImage, checkImages } from './lib/image.mjs'

function parseArgs(args) {
  const result = {
    check: false,
    positional: [],
    width: 600,
    maxKb: 100,
    dir: 'public/images',
    format: 'jpeg',
    widthMode: 'exact',
    height: undefined,
    aspect: undefined,
    fit: 'auto',
    position: 'center',
  }
  let i = 0
  while (i < args.length) {
    const a = args[i]
    if (a === '--check') result.check = true
    else if (a === '--width') result.width = parseInt(args[++i], 10)
    else if (a === '--height') result.height = parseInt(args[++i], 10)
    else if (a === '--aspect') result.aspect = args[++i]
    else if (a === '--fit') result.fit = args[++i]
    else if (a === '--position') result.position = args[++i]
    else if (a === '--max-kb') result.maxKb = parseInt(args[++i], 10)
    else if (a === '--dir') result.dir = args[++i]
    else if (a === '--format') result.format = args[++i]
    else if (a === '--width-mode') result.widthMode = args[++i]
    else if (!a.startsWith('--')) result.positional.push(a)
    i++
  }
  return result
}

function printUsage() {
  process.stderr.write(
    'Usage: node prepare-image.mjs <source> <output-name> [--width N] [--height N | --aspect R]\n' +
    '         [--fit auto|cover|pad-blur] [--position center|top|bottom|left|right|attention|entropy]\n' +
    '         [--max-kb N] [--dir path] [--format jpeg|keep]\n' +
    '       node prepare-image.mjs --check [--dir path] [--width N] [--height N | --aspect R]\n' +
    '         [--max-kb N] [--width-mode exact|at-least]\n'
  )
}

const opts = parseArgs(process.argv.slice(2))

if (opts.height != null && opts.aspect != null) {
  process.stderr.write('prepare-image: use --height or --aspect, not both\n')
  process.exit(1)
}

if (opts.check) {
  const findings = await checkImages({
    imageDir: opts.dir,
    width: opts.width,
    maxBytes: opts.maxKb * 1024,
    widthMode: opts.widthMode,
    height: opts.height,
    aspect: opts.aspect,
  })
  if (findings.length === 0) {
    const widthDesc = opts.widthMode === 'exact' ? `exactly ${opts.width}px` : `at least ${opts.width}px`
    const shapeDesc =
      opts.height != null ? `, ${opts.height}px tall` : opts.aspect != null ? `, ${opts.aspect} aspect` : ''
    console.log(
      `prepare-image check: all images comply (${widthDesc} wide${shapeDesc}, under ${opts.maxKb} KB)`
    )
  } else {
    for (const f of findings) {
      process.stderr.write(`prepare-image check: [${f.type}] ${f.file}: ${f.issue}\n`)
    }
    process.exit(1)
  }
} else if (opts.positional.length === 2) {
  const [source, outputName] = opts.positional
  const result = await prepareImage(source, outputName, {
    imageDir: opts.dir,
    width: opts.width,
    maxBytes: opts.maxKb * 1024,
    format: opts.format,
    height: opts.height,
    aspect: opts.aspect,
    fit: opts.fit,
    position: opts.position,
  })
  const qualityNote = result.quality != null ? `, quality ${result.quality}` : ''
  const fitNote = result.fit != null ? `, fit ${result.fit}` : ''
  console.log(
    `prepare-image: wrote ${result.outPath} ` +
    `(${result.width}x${result.height}, ${Math.round(result.bytes / 1024)} KB${qualityNote}${fitNote})`
  )
} else {
  printUsage()
  process.exit(1)
}
