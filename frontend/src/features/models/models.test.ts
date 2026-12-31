import { expect, test } from 'vitest'
import type { Device, ModelVersion, OnnxModel } from '../../api'
import { bestVersion, describeDevice, describeOnnx, fit, fitOfPictures, fitOfSpeech, nameFor, namesIn, parameterSize, progress, sameModel, usableForSpeech, usualSize, whatIsMissing } from './models'

const GB = 1024 ** 3

test('a download says how far it is', () => {
  expect(progress({ done: 0, total: 0, left: null })).toBe('Starting…')
  expect(progress({ done: GB, total: 2 * GB, left: null })).toBe('1.0 GB of 2.0 GB')
  expect(progress({ done: GB, total: 2 * GB, left: 20 })).toBe('1.0 GB of 2.0 GB, less than a minute left')
  expect(progress({ done: GB, total: 2 * GB, left: 70 })).toBe('1.0 GB of 2.0 GB, about 1 minute left')
  expect(progress({ done: GB, total: 2 * GB, left: 10_800 })).toBe('1.0 GB of 2.0 GB, about 3 hours left')
  expect(progress({ done: GB, total: GB, left: 0 })).toContain('Checking')
})

test('a file gives its model a name that Ollama takes', () => {
  expect(nameFor('My Model (v2).Q4_K_M.gguf')).toBe('my-model-v2.q4_k_m')
  expect(nameFor('--Ünïcode--.GGUF')).toBe('n-code')
  expect(nameFor(`${'a'.repeat(200)}.gguf`)).toHaveLength(80)
})

test('an ONNX model says what it does and how many kinds of objects it knows', () => {
  expect(nameFor('My Shop v2.ONNX')).toBe('my-shop-v2')
  const model = (does: string, kinds: number, ...names: string[]) =>
    describeOnnx({ capabilities: does ? [does] : [], parameter_size: '', kinds, names } as unknown as OnnxModel)
  expect(model('detect', 80)).toBe('Detects objects of 80 kinds · ONNX')
  expect(model('detect', 0, 'cat')).toBe('Detects objects of 1 kind · ONNX')
  expect(model('outline', 0)).toBe('Outlines objects · ONNX')
  expect(model('depth', 5)).toBe('Estimates depth · ONNX')
  expect(model('', 5)).toBe('Say what it does before you use it · ONNX')
})

test('an empty line keeps the place of a kind without a name', () => {
  expect(namesIn(' cat \r\n\ndog\n\n')).toEqual(['cat', '', 'dog'])
  expect(namesIn(' \n')).toEqual([])
})

test('a name without a version means the latest one', () => {
  expect(sameModel('qwen3.8', 'qwen3.8:latest')).toBe(true)
  expect(sameModel('hf.co/a/B-GGUF:Q4_K_M', 'hf.co/a/b-gguf:q4_k_m')).toBe(true)
  expect(sameModel('gemma4:12b', 'gemma4')).toBe(false)
})

const device = (memory: number, ...cards: number[]): Device =>
  ({ here: true, memory: memory * GB, cards: cards.map(size => ({ name: 'Card', memory: size * GB })), shared: false })
const mac = (memory: number): Device => ({ ...device(memory), shared: true })

test('a model is compared with the memory of the computer', () => {
  expect(fit(5 * GB, device(16, 8))).toBe('well')
  expect(fit(7 * GB, device(16, 8))).toBe('slow') // the chat needs memory as well
  expect(fit(17 * GB, device(16, 8))).toBe('slow')
  expect(fit(19 * GB, device(16, 8))).toBe('no')
  expect(fit(30 * GB, device(64, 24, 24))).toBe('well') // Ollama uses both cards
  expect(fit(5 * GB, device(16))).toBe('slow')
  expect(fit(5 * GB, mac(16))).toBe('well')
  expect(fit(10 * GB, mac(16))).toBe('slow')
  expect(fit(12 * GB, mac(16))).toBe('no')
})

test('nothing is said about a computer or a size that is not known', () => {
  expect(fit(5 * GB, null)).toBeNull()
  expect(fit(5 * GB, { ...device(0), here: false })).toBeNull()
  expect(fit(0, device(16, 8))).toBeNull()
})

test('a model that makes pictures needs one card for itself', () => {
  expect(fitOfPictures(20 * GB, device(64, 24, 24))).toBe('well')
  expect(fitOfPictures(30 * GB, device(64, 24, 24))).toBe('slow')
  expect(fitOfPictures(30 * GB, device(4, 24))).toBe('no')
  expect(fitOfPictures(8 * GB, mac(16))).toBe('well')
  expect(fitOfPictures(8 * GB, null)).toBeNull()
})

test('a model for speech runs on the processor, and needs more memory than its size', () => {
  expect(fitOfSpeech(1.09e9, device(8))).toBe('well')
  expect(fitOfSpeech(1.09e9, device(4, 24))).toBe('no')
  expect(fitOfSpeech(1.09e9, null)).toBeNull()
})

test('only complete models for speech are offered', () => {
  const kept = (name: string, installed: boolean) => ({ name, installed, size: 5, licence: '', missing: 0, removable: 5 })
  const models = [kept('whole', true), kept('part', false)]
  expect(usableForSpeech({ models, lacking: '' }).map(m => m.name)).toEqual(['whole'])
  expect(usableForSpeech({ models, lacking: 'no ONNX Runtime' })).toEqual([])
})

test('what is there of a model does not have to be downloaded', () => {
  expect(whatIsMissing({ size: 5 * GB, missing: 5 * GB, installed: false })).toBe('5.0 GB to download')
  expect(whatIsMissing({ size: 5 * GB, missing: 3 * GB, installed: false })).toBe('3.0 GB to download, 2.0 GB are already there')
  expect(whatIsMissing({ size: 5 * GB, missing: 0, installed: true })).toBe('5.0 GB')
})

test('a version that runs well is offered first', () => {
  const versions: ModelVersion[] = ([['UD-IQ2_M', 2], ['Q3_K_S', 3], ['Q3', 5], ['Q4', 8], ['Q8', 16]] as const)
    .map(([label, size]) => ({ name: label, label, size: size * GB, balanced: label === 'Q4' }))
  const first = (d: Device | null) => bestVersion(versions, size => fit(size, d))?.label
  expect(first(null)).toBe('Q4')
  expect(first(device(64, 24))).toBe('Q4') // not the largest: it would only be slower
  expect(first(device(64, 8))).toBe('Q3')
  expect(first(device(64))).toBe('Q4') // slow in any case
  expect(first(device(8))).toBe('Q3_K_S') // the only one that runs at all
  expect(first(device(64, 4))).toBe('Q4') // not one that answers badly
  expect(first(device(2))).toBe('Q4') // none fits
  expect(bestVersion([], () => null)).toBeUndefined()
})

test('sizes and computers are described', () => {
  expect(parameterSize(30_532_122_624)).toBe('30.5B')
  expect(parameterSize(596_049_920)).toBe('596M')
  expect(parameterSize(0)).toBe('')
  expect(Math.round(usualSize(30_532_122_624) / GB)).toBe(17)
  expect(describeDevice(device(126, 24))).toBe('Card (24 GB), 126 GB of memory')
  expect(describeDevice(mac(16))).toBe('16 GB of memory, shared with the graphics')
})
