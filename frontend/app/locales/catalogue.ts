import type { IconName } from '~/components/AppIcon.vue'

/**
 * Malay wording for catalogue text, which is in English only. The CSV stays the source: a product
 * or category that is missing here is shown in English, never guessed.
 */
const categories: Record<string, { ms: string; icon: IconName }> = {
  'Delivery robot': { ms: 'Robot penghantaran', icon: 'delivery' },
  'Reception robot': { ms: 'Robot penyambut tetamu', icon: 'reception' },
  'AI kiosk': { ms: 'Kiosk AI', icon: 'kiosk' },
  'Security robot': { ms: 'Robot keselamatan', icon: 'security' },
  'Inspection robot': { ms: 'Robot pemeriksaan', icon: 'inspection' },
  'Cleaning robot': { ms: 'Robot pembersihan', icon: 'cleaning' },
  'Disinfection robot': { ms: 'Robot nyahjangkit', icon: 'cleaning' },
  'Software': { ms: 'Perisian', icon: 'software' },
  'Telepresence robot': { ms: 'Robot telekehadiran', icon: 'telepresence' },
  'Drone': { ms: 'Dron', icon: 'drone' },
  'Education robot': { ms: 'Robot pendidikan', icon: 'education' },
}
const uses: Record<string, string> = {
  P01: 'Penghantaran ubat dan spesimen di hospital dengan laci berkunci',
  P02: 'Pengangkutan linen dan bekalan berat merentas tingkat',
  P03: 'Penghantaran dulang makanan di kantin dan restoran',
  P04: 'Menyambut pelawat dan memandu arah di lobi',
  P05: 'Kiosk soal jawab layan diri untuk kaunter awam',
  P06: 'Pembantu avatar beranimasi untuk kaunter hadapan dan limpahan pusat panggilan',
  P07: 'Rondaan perimeter luar bangunan dengan kamera terma',
  P08: 'Rondaan malam dalam bangunan dan amaran keganjilan',
  P09: 'Pemeriksaan pencawang dan bilik loji (bacaan terma dan tolok)',
  P10: 'Menyental lantai untuk dewan dan terminal besar',
  P11: 'Memvakum pejabat dan koridor',
  P12: 'Nyahjangkit UV-C untuk wad dan bilik',
  P13: 'Analitik video CCTV untuk mengira orang ramai dan amaran keselamatan',
  P14: 'Pengurusan giliran dan janji temu digital dengan makluman SMS',
  P15: 'OCR dan carian dokumen untuk rekod kerajaan yang diimbas',
  P16: 'Kehadiran pegawai dari jauh dan konsultasi video',
  P17: 'Tinjauan udara dan pemeriksaan tanah dan struktur',
  P18: 'Pelajaran STEM dan pengekodan untuk sekolah dan pusat TVET',
}
const settings: Record<string, string> = {
  'Indoor': 'Dalam bangunan', 'Outdoor': 'Luar bangunan', 'Indoor/Outdoor': 'Dalam dan luar bangunan', 'Cloud/On-premise': 'Awan atau di premis',
}

export function useCatalogueText() {
  const { lang } = useLanguage()
  const malay = computed(() => lang.value === 'ms')
  return {
    category: (name: string) => (malay.value ? categories[name]?.ms ?? name : name),
    use: (p: { id: string; use_case: string }) => (malay.value ? uses[p.id] ?? p.use_case : p.use_case),
    setting: (name: string) => (malay.value ? settings[name] ?? name : name),
    icon: (name: string): IconName => categories[name]?.icon ?? 'software',
  }
}
