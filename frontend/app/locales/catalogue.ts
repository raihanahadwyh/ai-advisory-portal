import type { IconName } from '~/components/AppIcon.vue'

/**
 * Malay wording for catalogue text, which is in English only. The CSV stays the source: a product
 * or category that is missing here is shown in English, never guessed. The key is the English text, not the
 * product ID, so a changed product never keeps the old translation.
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
  'Medicine and specimen delivery in hospitals with locked drawers': 'Penghantaran ubat dan spesimen di hospital dengan laci berkunci',
  'Heavy linen and supplies transport across floors': 'Pengangkutan linen dan bekalan berat merentas tingkat',
  'Food tray delivery in canteens and restaurants': 'Penghantaran dulang makanan di kantin dan restoran',
  'Visitor greeting and wayfinding in lobbies': 'Menyambut pelawat dan memandu arah di lobi',
  'Self-service Q&A kiosk for public counters': 'Kiosk soal jawab layan diri untuk kaunter awam',
  'Animated avatar assistant for front desks and call-centre overflow': 'Pembantu avatar beranimasi untuk kaunter hadapan dan limpahan pusat panggilan',
  'Outdoor perimeter patrol with thermal camera': 'Rondaan perimeter luar bangunan dengan kamera terma',
  'Indoor night patrol and anomaly alerts': 'Rondaan malam dalam bangunan dan amaran keganjilan',
  'Substation and plant room inspection (thermal and gauge reading)': 'Pemeriksaan pencawang dan bilik loji (bacaan terma dan tolok)',
  'Floor scrubbing for large halls and terminals': 'Menyental lantai untuk dewan dan terminal besar',
  'Vacuuming for offices and corridors': 'Memvakum pejabat dan koridor',
  'UV-C disinfection of wards and rooms': 'Nyahjangkit UV-C untuk wad dan bilik',
  'CCTV video analytics for crowd counting and safety alerts': 'Analitik video CCTV untuk mengira orang ramai dan amaran keselamatan',
  'Digital queue and appointment management with SMS alerts': 'Pengurusan giliran dan janji temu digital dengan makluman SMS',
  'Document OCR and search for scanned government records': 'OCR dan carian dokumen untuk rekod kerajaan yang diimbas',
  'Remote officer presence and video consultation': 'Kehadiran pegawai dari jauh dan konsultasi video',
  'Aerial survey and inspection of land and structures': 'Tinjauan udara dan pemeriksaan tanah dan struktur',
  'STEM and coding lessons for schools and TVET centres': 'Pelajaran STEM dan pengekodan untuk sekolah dan pusat TVET',
}
const settings: Record<string, string> = {
  'Indoor': 'Dalam bangunan', 'Outdoor': 'Luar bangunan', 'Indoor/Outdoor': 'Dalam dan luar bangunan', 'Cloud/On-premise': 'Awan atau di premis',
}

export function useCatalogueText() {
  const { lang } = useLanguage()
  const malay = computed(() => lang.value === 'ms')
  return {
    category: (p: { category: string; category_ms?: string | null }) => (malay.value ? categories[p.category]?.ms ?? p.category_ms ?? p.category : p.category),
    use: (p: { use_case: string; use_case_ms?: string | null }) => (malay.value ? uses[p.use_case] ?? p.use_case_ms ?? p.use_case : p.use_case),
    setting: (name: string) => (malay.value ? settings[name] ?? name : name),
    icon: (name: string): IconName => categories[name]?.icon ?? 'software',
  }
}
