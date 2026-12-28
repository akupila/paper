import type { Post } from './post'
import { detail3d } from './env'
import { PHONE } from './touch'
/** Keeps GPU time inside the frame budget: resolution, distant geometry and the least visible effects, one notch at a time with hysteresis. */
const LEVELS = [
  { scale: 0.80, steps: 24, ao: 12, blur: 12, far: 1, name: 'ultra' }, { scale: 0.70, steps: 20, ao: 10, blur: 10, far: 1, name: 'high+' }, { scale: 0.60, steps: 16, ao: 8, blur: 9, far: 1, name: 'high' }, { scale: 0.52, steps: 15, ao: 8, blur: 8, far: 0.9, name: 'medium+' },
  { scale: 0.45, steps: 14, ao: 6, blur: 7, far: 0.8, name: 'medium' }, { scale: 0.38, steps: 12, ao: 5, blur: 6, far: 0.65, name: 'low+' }, { scale: 0.32, steps: 9, ao: 4, blur: 4, far: 0.5, name: 'low' },
]
/** Holds 60 frames a second on the laptop this was made for. */
const START = PHONE ? 4 : 2
export class Governor {
  level = START; ms = 0; gpu = 0; locked = false; post: Post
  private late = 0; private good = 0; private hold = 90; private ceiling = 0; private forget = 0; private patience = 3600
  constructor(post: Post, start?: number) { this.post = post; if (start !== undefined) { this.level = start; this.locked = true } this.apply() }
  get info() { return LEVELS[this.level] }
  private apply() { const l = LEVELS[this.level]; this.post.setScale(l.scale); this.post.steps.value = l.steps; this.post.gtao.samples.value = l.ao; this.post.blurTaps.value = l.blur; detail3d.k = l.far; this.hold = 40; this.late = this.good = 0 }
  sample(gpu: number) { this.gpu = this.gpu ? this.gpu * 0.8 + gpu * 0.2 : gpu }
  /** Going down is judged by missed frames, not GPU milliseconds: Apple GPUs lower their clock under light load, which makes cheap frames look expensive.
   *  Going up needs headroom on the clock as well, and a step that failed is retried ever more rarely: each failed attempt is a stutter. */
  frame(ms: number, behind: number) {
    // a phone gives up everything above its starting level for 60 frames a second, but goes below it only to keep 30: that costs a lot of sharpness and gains little
    const slow = behind > 1, missed = PHONE && this.level >= START ? behind > 2 : slow
    if (ms > 90) return                                   // tab switch or one-off stall
    this.ms = this.ms ? this.ms * 0.95 + ms * 0.05 : ms; if (this.locked || --this.hold > 0) return
    if (this.forget > 0 && --this.forget === 0) this.ceiling = 0
    this.late = Math.max(0, this.late + (missed ? 1 : -0.08)); this.good = slow ? Math.max(0, this.good - 60) : this.good + 1
    if (this.late > 4 && this.level < LEVELS.length - 1) { this.level++; this.ceiling = this.level; this.forget = this.patience; this.patience = Math.min(this.patience * 2, 36000); this.apply() }
    else if (this.good > 300 && this.level > this.ceiling && (this.level > START || this.gpu < 10)) { this.level--; this.apply() }
  }
}
