/** The longer information pages. {days}, {date}, {n} are filled from the running service, so they cannot go out of date. */
export interface InfoSection { title: string; text: string[]; list?: string[] }
export interface InfoPage { title: string; lead: string; sections: InfoSection[] }
export type InfoName = 'privacy' | 'accessibility' | 'match'

export const pages: Record<InfoName, { en: InfoPage; ms: InfoPage }> = {
  privacy: {
    en: {
      title: 'Privacy',
      lead: 'What this portal records, why, and who can see it. This describes how the prototype works today. It is not an approved agency policy.',
      sections: [
        { title: 'What we collect', text: ['When you ask a question or describe a need, we record:'], list: ['your words, after masking', 'the answer or result, its sources and its outcome', 'the time, the language and how long it took', 'your account number if you are logged in', 'whether you marked the result as helpful'] },
        { title: 'Visitors who are not logged in', text: ['Your browser gets a random cookie so that you can continue your own request. We store only a scrambled form of it. It ends when you close the browser. Your network address is used for a moment to limit misuse and is not stored in the log.'] },
        { title: 'Why we record it', text: ['To find wrong or unhelpful results, to see which documents are missing, and to show later why an answer or recommendation was given.'] },
        { title: 'What is masked, and when', text: ['Malaysian identity card numbers, phone numbers and email addresses are replaced before your words leave our server for the AI service, and before they are saved.', 'Masking looks for patterns. It does not recognise names, addresses or unusual formats. Please do not enter them.'] },
        { title: 'What the AI service receives', text: ['Your masked words and the document passages needed to answer go to Google Gemini, outside this server. On the free plan that this prototype uses, Google states that it may use content to improve its products. Do not use this prototype for confidential information.'] },
        { title: 'Who can see the records', text: ['Only administrators can read the query log. Account emails are hidden by default, and showing them is recorded. Exports never contain them.'] },
        { title: 'How long we keep them', text: ['Entries are deleted automatically after {days} days. This period is a proposal for the agency to approve.', 'Records of what was done to documents, without their contents, are kept longer for audit.'] },
        { title: 'Other cookies', text: ['The portal stores your language and theme choice, and a login cookie for officers. There is no tracking or advertising.'] },
        { title: 'Questions or concerns', text: ['See the contact page. Quote the time of your request so that it can be found.'] },
      ],
    },
    ms: {
      title: 'Privasi',
      lead: 'Apa yang direkodkan oleh portal ini, sebabnya, dan siapa yang boleh melihatnya. Ini menerangkan cara prototaip berfungsi hari ini. Ini bukan dasar agensi yang telah diluluskan.',
      sections: [
        { title: 'Apa yang kami kumpul', text: ['Apabila anda bertanya atau menerangkan keperluan, kami merekodkan:'], list: ['tulisan anda, selepas maklumat peribadi ditutup', 'jawapan atau keputusan, sumbernya dan hasilnya', 'masa, bahasa dan tempoh yang diambil', 'nombor akaun anda jika anda log masuk', 'sama ada anda menandakan keputusan itu membantu'] },
        { title: 'Pelawat yang tidak log masuk', text: ['Pelayar anda menerima kuki rawak supaya anda boleh meneruskan permintaan sendiri. Kami hanya menyimpan bentuknya yang telah disulitkan sehala. Kuki itu tamat apabila anda menutup pelayar. Alamat rangkaian anda digunakan seketika untuk mengehadkan penyalahgunaan dan tidak disimpan dalam log.'] },
        { title: 'Mengapa kami merekodkannya', text: ['Untuk mengesan keputusan yang salah atau tidak membantu, melihat dokumen yang masih tiada, dan menunjukkan kemudian mengapa sesuatu jawapan atau cadangan diberikan.'] },
        { title: 'Apa yang ditutup, dan bila', text: ['Nombor kad pengenalan Malaysia, nombor telefon dan alamat e-mel digantikan sebelum tulisan anda meninggalkan pelayan kami untuk ke perkhidmatan AI, dan sebelum ia disimpan.', 'Penutupan ini berdasarkan corak. Ia tidak mengenali nama, alamat atau format luar biasa. Sila jangan masukkannya.'] },
        { title: 'Apa yang diterima oleh perkhidmatan AI', text: ['Tulisan anda yang telah ditutup dan petikan dokumen yang diperlukan dihantar kepada Google Gemini, di luar pelayan ini. Bagi pelan percuma yang digunakan oleh prototaip ini, Google menyatakan bahawa kandungan boleh digunakan untuk menambah baik produknya. Jangan gunakan prototaip ini untuk maklumat sulit.'] },
        { title: 'Siapa yang boleh melihat rekod', text: ['Hanya pentadbir boleh membaca log pertanyaan. E-mel akaun disembunyikan secara lalai, dan tindakan menunjukkannya direkodkan. Eksport tidak mengandungi e-mel.'] },
        { title: 'Berapa lama kami menyimpannya', text: ['Rekod dipadam secara automatik selepas {days} hari. Tempoh ini ialah cadangan untuk diluluskan oleh agensi.', 'Rekod tindakan terhadap dokumen, tanpa kandungannya, disimpan lebih lama untuk audit.'] },
        { title: 'Kuki lain', text: ['Portal menyimpan pilihan bahasa dan tema anda, serta kuki log masuk untuk pegawai. Tiada penjejakan atau iklan.'] },
        { title: 'Soalan atau kebimbangan', text: ['Lihat halaman hubungi. Nyatakan masa permintaan anda supaya rekodnya boleh dicari.'] },
      ],
    },
  },
  accessibility: {
    en: {
      title: 'Accessibility',
      lead: 'We build the portal towards WCAG 2.2 level AA. It has not had an independent accessibility audit.',
      sections: [
        { title: 'What you can expect', text: [], list: ['Everything works with a keyboard, and the focused item is always outlined.', 'Results, progress and errors are announced to screen readers.', 'Text and controls keep a contrast of at least 4.5 to 1 and 3 to 1, in the light and dark themes.', 'Colour is never the only sign of a result. Each has a word and a symbol.', 'You can pause the moving background. It does not move at all if your device asks for less motion.', 'Pages work from 320 pixels wide and at 200% zoom.'] },
        { title: 'Known limits', text: [], list: ['The official PDFs come from their publishers. Some are not tagged for screen readers. The portal shows the passage as text beside each answer.', 'We tested with automated tools and a keyboard, not yet with people who use assistive technology.'] },
        { title: 'Tell us about a barrier', text: ['See the contact page. Say which page you were on and what you were trying to do.'] },
      ],
    },
    ms: {
      title: 'Kebolehcapaian',
      lead: 'Kami membina portal ini ke arah WCAG 2.2 tahap AA. Ia belum melalui audit kebolehcapaian bebas.',
      sections: [
        { title: 'Apa yang boleh anda jangkakan', text: [], list: ['Semua fungsi boleh digunakan dengan papan kekunci, dan item yang aktif sentiasa digariskan.', 'Keputusan, kemajuan dan ralat diumumkan kepada pembaca skrin.', 'Teks dan kawalan mempunyai kontras sekurang-kurangnya 4.5 kepada 1 dan 3 kepada 1, dalam tema cerah dan gelap.', 'Warna tidak pernah menjadi satu-satunya petunjuk. Setiap keputusan ada perkataan dan simbol.', 'Anda boleh menjeda latar yang bergerak. Ia tidak bergerak langsung jika peranti anda meminta pergerakan dikurangkan.', 'Halaman berfungsi dari lebar 320 piksel dan pada zum 200%.'] },
        { title: 'Had yang diketahui', text: [], list: ['PDF rasmi datang daripada penerbitnya. Sesetengahnya tidak ditag untuk pembaca skrin. Portal menunjukkan petikan sebagai teks di sebelah setiap jawapan.', 'Kami menguji dengan alat automatik dan papan kekunci, belum lagi bersama pengguna teknologi bantuan.'] },
        { title: 'Beritahu kami tentang halangan', text: ['Lihat halaman hubungi. Nyatakan halaman yang anda gunakan dan apa yang anda cuba lakukan.'] },
      ],
    },
  },
  match: {
    en: {
      title: 'How we match',
      lead: 'How a product is recommended, who decides, and what a recommendation does not mean.',
      sections: [
        { title: 'Who does what', text: ['AI turns your words into a short list of requirements and later words the reasons. It never sees the products while reading your request, and it cannot choose or rank them.', 'Fixed rules compare your requirements with the catalogue. The same requirements always give the same result.'] },
        { title: 'What the labels mean', text: [], list: ['Exact match: the catalogue shows that every requirement we checked is met.', 'Partial match: made for your purpose, but at least one requirement is not met or not known.', 'Alternative: made for a related purpose, and it meets a requirement that most products do not. Its main gap comes first.', 'Considered, not recommended: related, but it meets nothing that sets it apart. A low price or indoor use alone is not a reason to recommend it.'] },
        { title: 'When something is not known', text: ['If the catalogue has no information, the result says “Not known”. It never counts as met.'] },
        { title: 'The order', text: ['Within one label, products with fewer gaps come first. After that: how closely the purpose fits, your preferences, price and delivery time. Price can never make up for a missed requirement.'] },
        { title: 'Where the products come from', text: ['The catalogue has {n} products, supplied with the assessment for this prototype. It was loaded on {date}. It does not name vendors or say when suppliers last updated their entries. The agency would need a published process for adding products.'] },
        { title: 'Neutrality', text: ['No vendor pays for a place, and vendors play no part in the order. A recommendation is not a procurement decision, an approval or an endorsement.'] },
      ],
    },
    ms: {
      title: 'Cara kami memadankan',
      lead: 'Bagaimana produk dicadangkan, siapa yang menentukan, dan apa yang tidak dimaksudkan oleh sesuatu cadangan.',
      sections: [
        { title: 'Siapa melakukan apa', text: ['AI menukar tulisan anda kepada senarai ringkas keperluan dan kemudian menulis sebabnya. AI tidak melihat produk semasa membaca permintaan anda, dan tidak boleh memilih atau menyusunnya.', 'Peraturan tetap membandingkan keperluan anda dengan katalog. Keperluan yang sama sentiasa memberikan keputusan yang sama.'] },
        { title: 'Maksud setiap label', text: [], list: ['Padanan tepat: katalog menunjukkan setiap keperluan yang disemak dipenuhi.', 'Padanan separa: dibuat untuk tujuan anda, tetapi sekurang-kurangnya satu keperluan tidak dipenuhi atau tidak diketahui.', 'Alternatif: dibuat untuk tujuan yang berkaitan, dan memenuhi keperluan yang kebanyakan produk tidak penuhi. Kekurangan utamanya dinyatakan dahulu.', 'Dipertimbangkan, tidak dicadangkan: berkaitan, tetapi tiada kelebihan yang membezakannya. Harga rendah atau kegunaan dalam bangunan sahaja bukan sebab untuk mencadangkannya.'] },
        { title: 'Apabila sesuatu tidak diketahui', text: ['Jika katalog tiada maklumat, keputusan menyatakan “Tidak diketahui”. Ia tidak pernah dikira sebagai dipenuhi.'] },
        { title: 'Susunan', text: ['Bagi label yang sama, produk dengan kekurangan paling sedikit didahulukan. Selepas itu: kesesuaian tujuan, pilihan anda, harga dan tempoh penghantaran. Harga tidak boleh menggantikan keperluan yang tidak dipenuhi.'] },
        { title: 'Dari mana datangnya produk', text: ['Katalog mempunyai {n} produk yang dibekalkan bersama penilaian untuk prototaip ini. Ia dimuatkan pada {date}. Ia tidak menamakan vendor atau menyatakan bila pembekal mengemas kini maklumat. Agensi memerlukan proses yang diterbitkan untuk menambah produk.'] },
        { title: 'Kesaksamaan', text: ['Tiada vendor membayar untuk disenaraikan, dan vendor tiada peranan dalam susunan. Cadangan bukan keputusan perolehan, kelulusan atau sokongan.'] },
      ],
    },
  },
}

export const contact = {
  en: {
    title: 'Contact', lead: 'For questions about a result, your records, or a barrier to using the portal.',
    none: 'The agency has not provided contact details yet. This portal is a prototype for a fictional agency, so none are shown instead of made-up ones.',
    tell: 'To help us find your request, include:', list: ['the date and time', 'whether it was a question or a request for a solution', 'what you expected instead'],
    warn: 'Do not send identity card numbers or confidential documents.', email: 'Email', phone: 'Phone',
  },
  ms: {
    title: 'Hubungi', lead: 'Untuk soalan tentang keputusan, rekod anda, atau halangan semasa menggunakan portal.',
    none: 'Agensi belum memberikan butiran hubungan. Portal ini ialah prototaip untuk agensi rekaan, jadi tiada butiran ditunjukkan supaya kami tidak mereka-rekanya.',
    tell: 'Untuk membantu kami mencari permintaan anda, sertakan:', list: ['tarikh dan masa', 'sama ada ia soalan atau permintaan penyelesaian', 'apa yang anda jangkakan'],
    warn: 'Jangan hantar nombor kad pengenalan atau dokumen sulit.', email: 'E-mel', phone: 'Telefon',
  },
}
