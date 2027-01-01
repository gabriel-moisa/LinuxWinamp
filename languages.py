"""Each translation is aligned with the English string list, validated on import."""

from library_translations import RO as LIBRARY_RO
from podcast_translations import RO as PODCAST_RO

LANGS = {}


def language(code, name, words):
    values = words.split("|")
    if code == "en":
        LANGS[code] = (name, dict(zip(values, values)))
    else:
        keys = LANGS["en"][1]
        assert len(values) == len(keys), (code, len(values), len(keys))
        LANGS[code] = (name, dict(zip(keys, values)))


language(
    "en",
    "English",
    "Add|Files|Folder|Open URL|Save playlist|Queue|Library|Favorites|History|Search|Title|Artist|Album|Time|Play|Pause|Stop|Previous|Next|Shuffle|Repeat|Track|Volume|Balance|Mute|Equalizer|Save preset|Reset|Settings|Language|Theme|System|Light|Dark|Close to tray|Show player|Hide|Quit|Compact mode|Shortcuts|Remove|Clear|Move up|Move down|Play next|Crossfade|Add to queue|Drop files here|No results|Error|Spectrum|Waveform|Full screen|Convert|Edit tags|Save|Cancel|Name|Ready|Playing|Paused|Stopped|Off|Tracks|Demo|Custom|Minimize to tray|Open playlist|Video|Sort|Select all",
)
language(
    "ro",
    "Română",
    "Adaugă|Fișiere|Dosar|Deschide URL|Salvează lista|Coadă|Bibliotecă|Favorite|Istoric|Caută|Titlu|Artist|Album|Durată|Redă|Pauză|Oprește|Anterior|Următor|Aleatoriu|Repetă|Piesă|Volum|Balans|Mut|Egalizator|Salvează presetarea|Resetează|Setări|Limbă|Temă|Sistem|Deschisă|Închisă|Închide în zona de notificări|Arată playerul|Ascunde|Ieșire|Mod compact|Scurtături|Elimină|Golește|Mută sus|Mută jos|Redă după piesa curentă|Suprapunere|Adaugă în coadă|Trage fișiere aici|Niciun rezultat|Eroare|Spectru|Formă de undă|Ecran complet|Convertește|Editează etichete|Salvează|Anulează|Nume|Pregătit|În redare|În pauză|Oprit|Dezactivat|Piese|Demo|Personalizat|Minimizează în zona de notificări|Deschide lista|Video|Sortează|Selectează tot",
)
language(
    "de",
    "Deutsch",
    "Hinzufügen|Dateien|Ordner|URL öffnen|Liste speichern|Warteschlange|Mediathek|Favoriten|Verlauf|Suchen|Titel|Interpret|Album|Dauer|Abspielen|Pause|Stopp|Zurück|Weiter|Zufall|Wiederholen|Titel|Lautstärke|Balance|Stumm|Equalizer|Profil speichern|Zurücksetzen|Einstellungen|Sprache|Design|System|Hell|Dunkel|Beim Schließen ausblenden|Player anzeigen|Ausblenden|Beenden|Kompaktmodus|Tastenkürzel|Entfernen|Leeren|Nach oben|Nach unten|Als Nächstes spielen|Überblenden|Einreihen|Dateien hier ablegen|Keine Ergebnisse|Fehler|Spektrum|Wellenform|Vollbild|Konvertieren|Tags bearbeiten|Speichern|Abbrechen|Name|Bereit|Wiedergabe|Pausiert|Gestoppt|Aus|Titel|Demo|Eigene|In Infobereich minimieren|Liste öffnen|Video|Sortieren|Alle auswählen",
)
language(
    "es",
    "Español",
    "Añadir|Archivos|Carpeta|Abrir URL|Guardar lista|Cola|Biblioteca|Favoritos|Historial|Buscar|Título|Artista|Álbum|Duración|Reproducir|Pausa|Detener|Anterior|Siguiente|Aleatorio|Repetir|Pista|Volumen|Balance|Silenciar|Ecualizador|Guardar ajuste|Restablecer|Ajustes|Idioma|Tema|Sistema|Claro|Oscuro|Cerrar a la bandeja|Mostrar reproductor|Ocultar|Salir|Modo compacto|Atajos|Quitar|Vaciar|Subir|Bajar|Reproducir después|Fundido cruzado|Añadir a la cola|Suelta archivos aquí|Sin resultados|Error|Espectro|Forma de onda|Pantalla completa|Convertir|Editar etiquetas|Guardar|Cancelar|Nombre|Listo|Reproduciendo|En pausa|Detenido|Desactivado|Pistas|Demo|Personalizado|Minimizar a la bandeja|Abrir lista|Vídeo|Ordenar|Seleccionar todo",
)
language(
    "fr",
    "Français",
    "Ajouter|Fichiers|Dossier|Ouvrir une URL|Enregistrer la liste|File|Bibliothèque|Favoris|Historique|Rechercher|Titre|Artiste|Album|Durée|Lecture|Pause|Arrêt|Précédent|Suivant|Aléatoire|Répéter|Piste|Volume|Balance|Muet|Égaliseur|Enregistrer le profil|Réinitialiser|Paramètres|Langue|Thème|Système|Clair|Sombre|Fermer dans la zone de notification|Afficher le lecteur|Masquer|Quitter|Mode compact|Raccourcis|Retirer|Vider|Monter|Descendre|Lire ensuite|Fondu enchaîné|Ajouter à la file|Déposez des fichiers ici|Aucun résultat|Erreur|Spectre|Forme d’onde|Plein écran|Convertir|Modifier les tags|Enregistrer|Annuler|Nom|Prêt|Lecture|En pause|Arrêté|Désactivé|Pistes|Démo|Personnalisé|Réduire dans la zone de notification|Ouvrir une liste|Vidéo|Trier|Tout sélectionner",
)
language(
    "it",
    "Italiano",
    "Aggiungi|File|Cartella|Apri URL|Salva playlist|Coda|Libreria|Preferiti|Cronologia|Cerca|Titolo|Artista|Album|Durata|Riproduci|Pausa|Ferma|Precedente|Successivo|Casuale|Ripeti|Traccia|Volume|Bilanciamento|Muto|Equalizzatore|Salva profilo|Ripristina|Impostazioni|Lingua|Tema|Sistema|Chiaro|Scuro|Chiudi nell’area di notifica|Mostra lettore|Nascondi|Esci|Modalità compatta|Scorciatoie|Rimuovi|Svuota|Sposta su|Sposta giù|Riproduci dopo|Dissolvenza|Aggiungi alla coda|Trascina i file qui|Nessun risultato|Errore|Spettro|Forma d’onda|Schermo intero|Converti|Modifica tag|Salva|Annulla|Nome|Pronto|Riproduzione|In pausa|Fermato|Disattivato|Tracce|Demo|Personalizzato|Riduci nell’area di notifica|Apri playlist|Video|Ordina|Seleziona tutto",
)
language(
    "pt",
    "Português",
    "Adicionar|Arquivos|Pasta|Abrir URL|Salvar lista|Fila|Biblioteca|Favoritos|Histórico|Buscar|Título|Artista|Álbum|Duração|Reproduzir|Pausar|Parar|Anterior|Próxima|Aleatório|Repetir|Faixa|Volume|Balanço|Silenciar|Equalizador|Salvar perfil|Redefinir|Configurações|Idioma|Tema|Sistema|Claro|Escuro|Fechar na bandeja|Mostrar reprodutor|Ocultar|Sair|Modo compacto|Atalhos|Remover|Limpar|Mover para cima|Mover para baixo|Reproduzir a seguir|Transição|Adicionar à fila|Solte arquivos aqui|Sem resultados|Erro|Espectro|Forma de onda|Tela cheia|Converter|Editar etiquetas|Salvar|Cancelar|Nome|Pronto|Reproduzindo|Pausado|Parado|Desativado|Faixas|Demo|Personalizado|Minimizar na bandeja|Abrir lista|Vídeo|Ordenar|Selecionar tudo",
)
language(
    "ru",
    "Русский",
    "Добавить|Файлы|Папка|Открыть URL|Сохранить список|Очередь|Медиатека|Избранное|История|Поиск|Название|Исполнитель|Альбом|Время|Играть|Пауза|Стоп|Назад|Вперёд|Перемешать|Повтор|Трек|Громкость|Баланс|Без звука|Эквалайзер|Сохранить настройки|Сброс|Настройки|Язык|Тема|Системная|Светлая|Тёмная|Закрывать в трей|Показать плеер|Скрыть|Выход|Компактный режим|Сочетания клавиш|Убрать|Очистить|Выше|Ниже|Играть следующим|Плавный переход|В очередь|Перетащите файлы сюда|Нет результатов|Ошибка|Спектр|Осциллограмма|Во весь экран|Преобразовать|Изменить теги|Сохранить|Отмена|Имя|Готов|Играет|Пауза|Остановлено|Выкл.|Треки|Демо|Свой|Свернуть в трей|Открыть список|Видео|Сортировать|Выбрать всё",
)
language(
    "zh",
    "简体中文",
    "添加|文件|文件夹|打开网址|保存播放列表|播放队列|媒体库|收藏|历史|搜索|标题|艺术家|专辑|时长|播放|暂停|停止|上一首|下一首|随机播放|重复|单曲|音量|平衡|静音|均衡器|保存预设|重置|设置|语言|主题|跟随系统|浅色|深色|关闭到托盘|显示播放器|隐藏|退出|迷你模式|快捷键|移除|清空|上移|下移|下一首播放|交叉淡化|加入队列|拖放文件到此处|无结果|错误|频谱|波形|全屏|转换|编辑标签|保存|取消|名称|就绪|播放中|已暂停|已停止|关|曲目|演示|自定义|最小化到托盘|打开播放列表|视频|排序|全选",
)
language(
    "ja",
    "日本語",
    "追加|ファイル|フォルダー|URLを開く|リストを保存|キュー|ライブラリ|お気に入り|履歴|検索|タイトル|アーティスト|アルバム|時間|再生|一時停止|停止|前へ|次へ|シャッフル|リピート|曲|音量|バランス|ミュート|イコライザー|設定を保存|リセット|設定|言語|テーマ|システム|ライト|ダーク|閉じてトレイに格納|プレーヤーを表示|隠す|終了|コンパクトモード|ショートカット|削除|クリア|上へ|下へ|次に再生|クロスフェード|キューに追加|ここにファイルをドロップ|結果なし|エラー|スペクトル|波形|全画面|変換|タグを編集|保存|キャンセル|名前|準備完了|再生中|一時停止中|停止中|オフ|曲|デモ|カスタム|トレイに最小化|リストを開く|動画|並べ替え|すべて選択",
)
language(
    "ar",
    "العربية",
    "إضافة|ملفات|مجلد|فتح رابط|حفظ القائمة|قائمة التشغيل|المكتبة|المفضلة|السجل|بحث|العنوان|الفنان|الألبوم|المدة|تشغيل|إيقاف مؤقت|إيقاف|السابق|التالي|عشوائي|تكرار|مقطع|الصوت|التوازن|كتم|معادل الصوت|حفظ الإعداد|إعادة ضبط|الإعدادات|اللغة|المظهر|النظام|فاتح|داكن|الإغلاق إلى صينية النظام|إظهار المشغل|إخفاء|خروج|الوضع المصغر|الاختصارات|إزالة|مسح|تحريك لأعلى|تحريك لأسفل|تشغيل تالياً|تلاشي متداخل|إضافة إلى القائمة|أسقط الملفات هنا|لا توجد نتائج|خطأ|الطيف|الموجة|ملء الشاشة|تحويل|تعديل الوسوم|حفظ|إلغاء|الاسم|جاهز|قيد التشغيل|متوقف مؤقتاً|متوقف|معطل|مقاطع|تجريبي|مخصص|تصغير إلى صينية النظام|فتح القائمة|فيديو|ترتيب|تحديد الكل",
)
language(
    "hi",
    "हिन्दी",
    "जोड़ें|फ़ाइलें|फ़ोल्डर|URL खोलें|सूची सहेजें|कतार|संग्रह|पसंदीदा|इतिहास|खोजें|शीर्षक|कलाकार|एल्बम|समय|चलाएँ|रोकें|बंद करें|पिछला|अगला|फेरबदल|दोहराएँ|ट्रैक|आवाज़|संतुलन|म्यूट|इक्वलाइज़र|प्रीसेट सहेजें|रीसेट|सेटिंग्स|भाषा|थीम|सिस्टम|हल्का|गहरा|ट्रे में बंद करें|प्लेयर दिखाएँ|छिपाएँ|बाहर निकलें|छोटा मोड|शॉर्टकट|हटाएँ|साफ़ करें|ऊपर|नीचे|इसके बाद चलाएँ|क्रॉसफ़ेड|कतार में जोड़ें|फ़ाइलें यहाँ छोड़ें|कोई परिणाम नहीं|त्रुटि|स्पेक्ट्रम|तरंग|पूर्ण स्क्रीन|बदलें|टैग संपादित करें|सहेजें|रद्द करें|नाम|तैयार|चल रहा है|विराम|बंद|बंद|ट्रैक|डेमो|कस्टम|ट्रे में छोटा करें|सूची खोलें|वीडियो|क्रमबद्ध करें|सभी चुनें",
)

for code, words in zip(
    LANGS,
    [
        ("Minimize", "Maximize"),
        ("Minimizează", "Maximizează"),
        ("Minimieren", "Maximieren"),
        ("Minimizar", "Maximizar"),
        ("Réduire", "Agrandir"),
        ("Riduci", "Ingrandisci"),
        ("Minimizar", "Maximizar"),
        ("Свернуть", "Развернуть"),
        ("最小化", "最大化"),
        ("最小化", "最大化"),
        ("تصغير", "تكبير"),
        ("छोटा करें", "बड़ा करें"),
    ],
):
    LANGS[code][1].update(zip(["Minimize", "Maximize"], words))

more = {
    "en": "Open files|Jump to time|Remaining time|Move to top|Move to bottom|Stop after current|Enqueue on double-click|Open folder",
    "ro": "Deschide fișiere|Salt la timp|Timp rămas|Mută la început|Mută la final|Oprește după piesa curentă|Adaugă în coadă la dublu clic|Deschide dosar",
    "de": "Dateien öffnen|Zu Zeit springen|Restzeit|Ganz nach oben|Ganz nach unten|Nach aktuellem Titel stoppen|Bei Doppelklick einreihen|Ordner öffnen",
    "es": "Abrir archivos|Ir al tiempo|Tiempo restante|Mover al inicio|Mover al final|Parar después de esta pista|Encolar con doble clic|Abrir carpeta",
    "fr": "Ouvrir des fichiers|Aller au temps|Temps restant|Déplacer en tête|Déplacer à la fin|Arrêter après ce titre|Ajouter à la file au double-clic|Ouvrir un dossier",
    "it": "Apri file|Vai al tempo|Tempo rimanente|Sposta in cima|Sposta in fondo|Arresta dopo il brano|Accoda con doppio clic|Apri cartella",
    "pt": "Abrir arquivos|Ir para tempo|Tempo restante|Mover para o início|Mover para o fim|Parar após a faixa|Enfileirar com clique duplo|Abrir pasta",
    "ru": "Открыть файлы|Перейти ко времени|Осталось|В начало|В конец|Остановить после трека|В очередь двойным щелчком|Открыть папку",
    "zh": "打开文件|跳转至时间|剩余时间|移至顶部|移至底部|播完当前曲目后停止|双击加入队列|打开文件夹",
    "ja": "ファイルを開く|時間を指定|残り時間|先頭へ|末尾へ|この曲の後で停止|ダブルクリックでキューに追加|フォルダーを開く",
    "ar": "فتح ملفات|انتقال إلى وقت|الوقت المتبقي|نقل إلى الأعلى|نقل إلى الأسفل|إيقاف بعد المقطع الحالي|إضافة إلى القائمة بالنقر المزدوج|فتح مجلد",
    "hi": "फ़ाइलें खोलें|समय पर जाएँ|शेष समय|शीर्ष पर ले जाएँ|अंत में ले जाएँ|इस ट्रैक के बाद रोकें|डबल क्लिक पर कतार में जोड़ें|फ़ोल्डर खोलें",
}
for code, words in more.items():
    LANGS[code][1].update(zip(more["en"].split("|"), words.split("|"), strict=True))


def extend(translations):
    """Add vocabulary for all supported locales, validating every column."""
    if set(translations) != set(LANGS):
        raise ValueError("Missing or unexpected locales")
    keys = translations["en"].split("|")
    for code, words in translations.items():
        LANGS[code][1].update(zip(keys, words.split("|"), strict=True))


extend(
    {
        "en": "Playlists|New playlist|Rename|Delete playlist|Add to playlist|Save queue as playlist|Name already used|Create a playlist|Add files to playlist",
        "ro": "Liste de redare|Listă nouă|Redenumește|Șterge lista|Adaugă în listă|Salvează coada ca listă|Numele este deja folosit|Creează o listă de redare|Adaugă fișiere în listă",
        "de": "Wiedergabelisten|Neue Liste|Umbenennen|Liste löschen|Zur Liste hinzufügen|Warteschlange als Liste speichern|Name bereits vergeben|Wiedergabeliste erstellen|Dateien zur Liste hinzufügen",
        "es": "Listas|Nueva lista|Renombrar|Eliminar lista|Añadir a lista|Guardar cola como lista|El nombre ya existe|Crear una lista|Añadir archivos a la lista",
        "fr": "Listes|Nouvelle liste|Renommer|Supprimer la liste|Ajouter à la liste|Enregistrer la file comme liste|Nom déjà utilisé|Créer une liste|Ajouter des fichiers à la liste",
        "it": "Playlist|Nuova playlist|Rinomina|Elimina playlist|Aggiungi alla playlist|Salva coda come playlist|Nome già in uso|Crea una playlist|Aggiungi file alla playlist",
        "pt": "Listas|Nova lista|Renomear|Excluir lista|Adicionar à lista|Salvar fila como lista|Nome já usado|Criar uma lista|Adicionar arquivos à lista",
        "ru": "Плейлисты|Новый плейлист|Переименовать|Удалить плейлист|В плейлист|Сохранить очередь как плейлист|Это имя уже занято|Создать плейлист|Добавить файлы в плейлист",
        "zh": "播放列表|新建播放列表|重命名|删除播放列表|添加到播放列表|将队列另存为播放列表|名称已被使用|创建播放列表|将文件添加到播放列表",
        "ja": "プレイリスト|新規プレイリスト|名前を変更|プレイリストを削除|プレイリストに追加|キューをプレイリストとして保存|使用済みの名前です|プレイリストを作成|プレイリストにファイルを追加",
        "ar": "قوائم التشغيل|قائمة جديدة|إعادة تسمية|حذف القائمة|إضافة إلى قائمة|حفظ طابور التشغيل كقائمة|الاسم مستخدم بالفعل|إنشاء قائمة تشغيل|إضافة ملفات إلى القائمة",
        "hi": "प्लेलिस्ट|नई प्लेलिस्ट|नाम बदलें|प्लेलिस्ट हटाएँ|प्लेलिस्ट में जोड़ें|कतार को प्लेलिस्ट के रूप में सहेजें|नाम पहले से मौजूद है|प्लेलिस्ट बनाएँ|प्लेलिस्ट में फ़ाइलें जोड़ें",
    }
)

extend(
    {
        "en": "Locate file|File missing|Replace existing file?",
        "ro": "Localizează fișierul|Fișier lipsă|Înlocuiești fișierul existent?",
        "de": "Datei suchen|Datei fehlt|Vorhandene Datei ersetzen?",
        "es": "Localizar archivo|Falta el archivo|¿Reemplazar el archivo existente?",
        "fr": "Localiser le fichier|Fichier introuvable|Remplacer le fichier existant ?",
        "it": "Trova file|File mancante|Sostituire il file esistente?",
        "pt": "Localizar arquivo|Arquivo ausente|Substituir arquivo existente?",
        "ru": "Найти файл|Файл отсутствует|Заменить существующий файл?",
        "zh": "定位文件|文件丢失|替换已有文件？",
        "ja": "ファイルを探す|ファイルが見つかりません|既存のファイルを置き換えますか？",
        "ar": "تحديد موقع الملف|الملف مفقود|هل تريد استبدال الملف الموجود؟",
        "hi": "फ़ाइल ढूँढें|फ़ाइल नहीं मिली|मौजूदा फ़ाइल बदलें?",
    }
)

extend(
    {
        "en": "Fade out and stop|Invert selection|Reverse order|Randomize order|Menu|Keep selected tracks",
        "ro": "Oprire treptată|Inversează selecția|Inversează ordinea|Amestecă lista|Meniu|Păstrează piesele selectate",
        "de": "Ausblenden und stoppen|Auswahl umkehren|Reihenfolge umkehren|Liste mischen|Menü|Auswahl behalten",
        "es": "Atenuar y parar|Invertir selección|Invertir orden|Mezclar lista|Menú|Conservar selección",
        "fr": "Arrêt en fondu|Inverser la sélection|Inverser l’ordre|Mélanger la liste|Menu|Garder la sélection",
        "it": "Arresta in dissolvenza|Inverti selezione|Inverti ordine|Mescola elenco|Menu|Mantieni selezione",
        "pt": "Parar gradualmente|Inverter seleção|Inverter ordem|Embaralhar lista|Menu|Manter seleção",
        "ru": "Плавная остановка|Обратить выделение|В обратном порядке|Перемешать список|Меню|Оставить выделенные",
        "zh": "淡出并停止|反向选择|反转顺序|随机排序|菜单|保留所选曲目",
        "ja": "フェードアウトして停止|選択を反転|逆順にする|順序をシャッフル|メニュー|選択曲のみ残す",
        "ar": "خفض الصوت ثم الإيقاف|عكس التحديد|عكس الترتيب|ترتيب عشوائي|القائمة|الاحتفاظ بالمحدد",
        "hi": "धीरे बंद करें|चयन उलटें|क्रम उलटें|क्रम मिलाएँ|मेनू|चयनित ट्रैक रखें",
    }
)

extend(
    {
        "en": "Album artist|Genre|Date|Track number|Disc number|File changed|File info|Saving",
        "ro": "Artistul albumului|Gen|Dată|Numărul piesei|Numărul discului|Fișierul a fost modificat|Informații fișier|Se salvează",
        "de": "Albuminterpret|Genre|Datum|Titelnummer|CD-Nummer|Datei wurde geändert|Dateiinformationen|Speichern",
        "es": "Artista del álbum|Género|Fecha|Número de pista|Número de disco|El archivo ha cambiado|Información del archivo|Guardando",
        "fr": "Artiste de l’album|Genre|Date|Numéro de piste|Numéro du disque|Le fichier a changé|Informations sur le fichier|Enregistrement",
        "it": "Artista album|Genere|Data|Numero traccia|Numero disco|File modificato|Informazioni file|Salvataggio",
        "pt": "Artista do álbum|Gênero|Data|Número da faixa|Número do disco|Arquivo alterado|Informações do arquivo|Salvando",
        "ru": "Исполнитель альбома|Жанр|Дата|Номер трека|Номер диска|Файл изменён|Информация о файле|Сохранение",
        "zh": "专辑艺术家|流派|日期|曲目编号|唱片编号|文件已更改|文件信息|正在保存",
        "ja": "アルバムアーティスト|ジャンル|日付|トラック番号|ディスク番号|ファイルが変更されました|ファイル情報|保存中",
        "ar": "فنان الألبوم|النوع|التاريخ|رقم المقطع|رقم القرص|تم تغيير الملف|معلومات الملف|جارٍ الحفظ",
        "hi": "एल्बम कलाकार|शैली|तारीख|ट्रैक संख्या|डिस्क संख्या|फ़ाइल बदल गई|फ़ाइल जानकारी|सहेजा जा रहा है",
    }
)

extend(
    {
        "en": "Restored the backup session|Unreadable settings. Using defaults.",
        "ro": "Sesiune restaurată din copia de siguranță|Setările nu pot fi citite. Se folosesc valorile implicite.",
        "de": "Sitzung aus Sicherung wiederhergestellt|Einstellungen nicht lesbar. Standardwerte werden verwendet.",
        "es": "Sesión restaurada desde la copia de seguridad|No se pudieron leer los ajustes. Se usarán los predeterminados.",
        "fr": "Session restaurée depuis la sauvegarde|Réglages illisibles. Utilisation des valeurs par défaut.",
        "it": "Sessione ripristinata dal backup|Impostazioni illeggibili. Uso dei valori predefiniti.",
        "pt": "Sessão restaurada da cópia de segurança|Não foi possível ler as definições. Serão usados os valores padrão.",
        "ru": "Сеанс восстановлен из резервной копии|Не удалось прочитать настройки. Используются исходные значения.",
        "zh": "已从备份恢复会话|无法读取设置。将使用默认值。",
        "ja": "バックアップからセッションを復元しました|設定を読み込めません。初期値を使用します。",
        "ar": "تمت استعادة الجلسة من النسخة الاحتياطية|تعذرت قراءة الإعدادات. ستُستخدم القيم الافتراضية.",
        "hi": "बैकअप से सत्र बहाल किया गया|सेटिंग्स पढ़ी नहीं जा सकीं। डिफ़ॉल्ट मान उपयोग में हैं।",
    }
)

extend(
    {
        "en": "Reconnect to interrupted streams|Connecting|Buffering|Reconnecting|Stream disconnected",
        "ro": "Reconectare la fluxurile întrerupte|Conectare|Se încarcă|Reconectare|Flux întrerupt",
        "de": "Unterbrochene Streams erneut verbinden|Verbindung wird aufgebaut|Puffern|Erneut verbinden|Stream getrennt",
        "es": "Reconectar transmisiones interrumpidas|Conectando|Cargando|Reconectando|Transmisión interrumpida",
        "fr": "Se reconnecter aux flux interrompus|Connexion|Mise en mémoire tampon|Reconnexion|Flux interrompu",
        "it": "Riconnetti i flussi interrotti|Connessione|Caricamento|Riconnessione|Flusso interrotto",
        "pt": "Voltar a ligar a transmissões interrompidas|A ligar|A carregar|A restabelecer ligação|Transmissão interrompida",
        "ru": "Переподключаться при обрыве потока|Подключение|Буферизация|Повторное подключение|Поток прерван",
        "zh": "自动重连中断的媒体流|正在连接|正在缓冲|正在重新连接|媒体流已断开",
        "ja": "中断したストリームに再接続|接続中|バッファリング中|再接続中|ストリームが切断されました",
        "ar": "إعادة الاتصال عند انقطاع البث|جارٍ الاتصال|تخزين مؤقت|إعادة الاتصال|انقطع البث",
        "hi": "बाधित स्ट्रीम से फिर जुड़ें|जुड़ रहा है|बफ़र हो रहा है|फिर जुड़ रहा है|स्ट्रीम बाधित हुई",
    }
)

extend(
    {
        "en": "Enabled|Preset|Frequency bands|Classic|Preamp|Import presets|Export preset|Delete preset|Replace existing preset?|Invalid EQF preset",
        "ro": "Activat|Presetare|Benzi de frecvență|Clasic|Preamplificare|Importă presetări|Exportă presetarea|Șterge presetarea|Înlocuiești presetarea existentă?|Presetare EQF nevalidă",
        "de": "Aktiviert|Voreinstellung|Frequenzbänder|Klassisch|Vorverstärkung|Voreinstellungen importieren|Voreinstellung exportieren|Voreinstellung löschen|Vorhandene Voreinstellung ersetzen?|Ungültige EQF-Voreinstellung",
        "es": "Activado|Preajuste|Bandas de frecuencia|Clásico|Preamplificador|Importar preajustes|Exportar preajuste|Eliminar preajuste|¿Reemplazar preajuste existente?|Preajuste EQF no válido",
        "fr": "Activé|Préréglage|Bandes de fréquences|Classique|Préampli|Importer des préréglages|Exporter le préréglage|Supprimer le préréglage|Remplacer le préréglage existant ?|Préréglage EQF non valide",
        "it": "Attivo|Preimpostazione|Bande di frequenza|Classico|Preamplificatore|Importa preimpostazioni|Esporta preimpostazione|Elimina preimpostazione|Sostituire la preimpostazione esistente?|Preimpostazione EQF non valida",
        "pt": "Ativado|Predefinição|Bandas de frequência|Clássico|Pré-amplificador|Importar predefinições|Exportar predefinição|Eliminar predefinição|Substituir a predefinição existente?|Predefinição EQF inválida",
        "ru": "Включено|Предустановка|Полосы частот|Классика|Предусилитель|Импорт предустановок|Экспорт предустановки|Удалить предустановку|Заменить существующую предустановку?|Неверная предустановка EQF",
        "zh": "启用|预设|频段|经典|前置放大|导入预设|导出预设|删除预设|替换已有预设？|无效的 EQF 预设",
        "ja": "有効|プリセット|周波数帯|クラシック|プリアンプ|プリセットを読み込む|プリセットを書き出す|プリセットを削除|既存のプリセットを置き換えますか？|無効な EQF プリセット",
        "ar": "مفعّل|إعداد مسبق|نطاقات التردد|كلاسيكي|مضخم أولي|استيراد إعدادات مسبقة|تصدير الإعداد المسبق|حذف الإعداد المسبق|استبدال الإعداد المسبق الحالي؟|إعداد EQF غير صالح",
        "hi": "सक्षम|प्रीसेट|फ़्रीक्वेंसी बैंड|क्लासिक|प्रीएम्प|प्रीसेट आयात करें|प्रीसेट निर्यात करें|प्रीसेट हटाएँ|मौजूदा प्रीसेट बदलें?|अमान्य EQF प्रीसेट",
    }
)

extend(
    {
        "en": "Untagged|Prevent clipping|Use only the selected gain type",
        "ro": "Fără etichete|Previne distorsiunile de vârf|Folosește doar tipul de ajustare selectat",
        "de": "Ohne Tags|Übersteuerung vermeiden|Nur den gewählten Pegeltyp verwenden",
        "es": "Sin etiquetas|Evitar la saturación|Usar solo el tipo de ajuste seleccionado",
        "fr": "Sans balises|Éviter l’écrêtage|Utiliser uniquement le type de gain choisi",
        "it": "Senza tag|Evita la distorsione dei picchi|Usa solo il tipo di guadagno selezionato",
        "pt": "Sem etiquetas|Evitar saturação|Usar apenas o tipo de ganho selecionado",
        "ru": "Без тегов|Предотвращать перегрузку|Только выбранный тип усиления",
        "zh": "无标签|防止削波|仅使用所选的增益类型",
        "ja": "タグなし|クリッピングを防止|選択した種類のゲインのみ使用",
        "ar": "بلا وسوم|منع قص الإشارة|استخدام نوع الكسب المحدد فقط",
        "hi": "बिना टैग|क्लिपिंग रोकें|केवल चुने हुए प्रकार का गेन इस्तेमाल करें",
    }
)

extend(
    {
        "en": "Audio track|Subtitles",
        "ro": "Pistă audio|Subtitrări",
        "de": "Tonspur|Untertitel",
        "es": "Pista de audio|Subtítulos",
        "fr": "Piste audio|Sous-titres",
        "it": "Traccia audio|Sottotitoli",
        "pt": "Faixa de áudio|Legendas",
        "ru": "Аудиодорожка|Субтитры",
        "zh": "音轨|字幕",
        "ja": "音声トラック|字幕",
        "ar": "المسار الصوتي|الترجمة",
        "hi": "ऑडियो ट्रैक|उपशीर्षक",
    }
)

extend(
    {
        "en": "Radio stations",
        "ro": "Posturi radio",
        "de": "Radiosender",
        "es": "Emisoras de radio",
        "fr": "Stations de radio",
        "it": "Stazioni radio",
        "pt": "Estações de rádio",
        "ru": "Радиостанции",
        "zh": "电台",
        "ja": "ラジオ局",
        "ar": "محطات الراديو",
        "hi": "रेडियो स्टेशन",
    }
)

extend(
    {
        "en": "Import playlists|Importing playlists",
        "ro": "Importă liste de redare|Se importă listele de redare",
        "de": "Wiedergabelisten importieren|Wiedergabelisten werden importiert",
        "es": "Importar listas de reproducción|Importando listas de reproducción",
        "fr": "Importer des listes de lecture|Importation des listes de lecture",
        "it": "Importa playlist|Importazione delle playlist",
        "pt": "Importar listas de reprodução|Importando listas de reprodução",
        "ru": "Импортировать плейлисты|Импорт плейлистов",
        "zh": "导入播放列表|正在导入播放列表",
        "ja": "プレイリストをインポート|プレイリストをインポート中",
        "ar": "استيراد قوائم التشغيل|جارٍ استيراد قوائم التشغيل",
        "hi": "प्लेलिस्ट आयात करें|प्लेलिस्ट आयात की जा रही हैं",
    }
)

extend(
    {
        "en": "All countries",
        "ro": "Toate țările",
        "de": "Alle Länder",
        "es": "Todos los países",
        "fr": "Tous les pays",
        "it": "Tutti i paesi",
        "pt": "Todos os países",
        "ru": "Все страны",
        "zh": "所有国家",
        "ja": "すべての国",
        "ar": "كل البلدان",
        "hi": "सभी देश",
    }
)

extend(
    {
        "en": "Stream timed out",
        "ro": "A expirat timpul de așteptare pentru flux",
        "de": "Zeitüberschreitung beim Stream",
        "es": "Se agotó el tiempo de espera de la transmisión",
        "fr": "Délai d’attente du flux dépassé",
        "it": "Tempo di attesa dello stream scaduto",
        "pt": "Tempo de espera da transmissão esgotado",
        "ru": "Время ожидания потока истекло",
        "zh": "流媒体连接超时",
        "ja": "ストリームがタイムアウトしました",
        "ar": "انتهت مهلة انتظار البث",
        "hi": "स्ट्रीम का समय समाप्त हो गया",
    }
)

extend(
    {
        "en": "Remove results|Save results as playlist|List changed. Try again.",
        "ro": "Elimină rezultatele|Salvează rezultatele ca listă|Lista s-a schimbat. Încearcă din nou.",
        "de": "Ergebnisse entfernen|Ergebnisse als Wiedergabeliste speichern|Liste geändert. Erneut versuchen.",
        "es": "Quitar resultados|Guardar resultados como lista|La lista ha cambiado. Inténtalo de nuevo.",
        "fr": "Retirer les résultats|Enregistrer les résultats comme liste|La liste a changé. Réessayez.",
        "it": "Rimuovi risultati|Salva risultati come playlist|La lista è cambiata. Riprova.",
        "pt": "Remover resultados|Salvar resultados como lista|A lista mudou. Tente novamente.",
        "ru": "Удалить результаты|Сохранить результаты как плейлист|Список изменился. Повторите попытку.",
        "zh": "移除搜索结果|将结果保存为播放列表|列表已更改，请重试。",
        "ja": "検索結果を削除|検索結果をプレイリストとして保存|リストが変更されました。もう一度お試しください。",
        "ar": "إزالة النتائج|حفظ النتائج كقائمة تشغيل|تغيرت القائمة. حاول مرة أخرى.",
        "hi": "परिणाम हटाएँ|परिणामों को प्लेलिस्ट के रूप में सहेजें|सूची बदल गई है। फिर प्रयास करें।",
    }
)

extend(
    {
        "en": "Columns|Row number|Hide empty columns|Country|Format|Bitrate|Restore",
        "ro": "Coloane|Număr de ordine|Ascunde coloanele goale|Țară|Format|Rată de biți|Restabilește",
        "de": "Spalten|Zeilennummer|Leere Spalten ausblenden|Land|Format|Bitrate|Wiederherstellen",
        "es": "Columnas|Número de fila|Ocultar columnas vacías|País|Formato|Tasa de bits|Restaurar",
        "fr": "Colonnes|Numéro de ligne|Masquer les colonnes vides|Pays|Format|Débit|Restaurer",
        "it": "Colonne|Numero di riga|Nascondi colonne vuote|Paese|Formato|Bitrate|Ripristina",
        "pt": "Colunas|Número da linha|Ocultar colunas vazias|País|Formato|Taxa de bits|Restaurar",
        "ru": "Столбцы|Номер строки|Скрывать пустые столбцы|Страна|Формат|Битрейт|Восстановить",
        "zh": "列|行号|隐藏空列|国家或地区|格式|比特率|还原",
        "ja": "列|行番号|空の列を隠す|国|形式|ビットレート|元に戻す",
        "ar": "الأعمدة|رقم الصف|إخفاء الأعمدة الفارغة|البلد|التنسيق|معدل البت|استعادة",
        "hi": "कॉलम|पंक्ति संख्या|खाली कॉलम छिपाएँ|देश|फ़ॉर्मैट|बिट दर|पुनर्स्थापित करें",
    }
)

extend(
    {
        "en": "Skins|Invalid skin|Dock|Detach|Side by side|Scale|Auto EQ",
        "ro": "Aspecte Winamp|Aspect incompatibil|Atașează|Desprinde|Alăturat|Scară|Egalizare automată",
        "de": "Skins|Ungültiger Skin|Andocken|Abtrennen|Nebeneinander|Skalierung|Automatischer EQ",
        "es": "Pieles|Piel no válida|Acoplar|Separar|En paralelo|Escala|Ecualización automática",
        "fr": "Habillages|Habillage invalide|Ancrer|Détacher|Côte à côte|Échelle|Égalisation automatique",
        "it": "Skin|Skin non valida|Aggancia|Sgancia|Affianca|Scala|Equalizzazione automatica",
        "pt": "Aparências|Aparência inválida|Ancorar|Separar|Lado a lado|Escala|Equalização automática",
        "ru": "Обложки|Неверная обложка|Закрепить|Отсоединить|Рядом|Масштаб|Автоэквалайзер",
        "zh": "皮肤|无效皮肤|停靠|分离|并排|缩放|自动均衡",
        "ja": "スキン|無効なスキン|固定|切り離す|横に並べる|倍率|自動イコライザー",
        "ar": "المظاهر|مظهر غير صالح|إرساء|فصل|جنباً إلى جنب|المقياس|معادل تلقائي",
        "hi": "स्किन|अमान्य स्किन|जोड़ें|अलग करें|साथ-साथ|स्केल|स्वचालित इक्वलाइज़र",
    }
)

extend(
    {
        "en": "Dock all|Drag onto player to dock|Smooth graphics",
        "ro": "Atașează toate ferestrele|Trage pe player pentru a atașa|Netezire grafică",
        "de": "Alle andocken|Zum Andocken auf den Player ziehen|Grafiken glätten",
        "es": "Acoplar todo|Arrastra al reproductor para acoplar|Suavizar gráficos",
        "fr": "Tout ancrer|Glisser sur le lecteur pour ancrer|Lisser les graphismes",
        "it": "Aggancia tutto|Trascina sul lettore per agganciare|Smussa grafica",
        "pt": "Ancorar tudo|Arraste para o leitor para ancorar|Suavizar gráficos",
        "ru": "Закрепить все|Перетащите на плеер для закрепления|Сглаживание графики",
        "zh": "全部停靠|拖到播放器上以停靠|平滑图形",
        "ja": "すべて固定|プレーヤーにドラッグして固定|描画を滑らかにする",
        "ar": "إرساء الكل|اسحب إلى المشغل للإرساء|تنعيم الرسومات",
        "hi": "सभी जोड़ें|जोड़ने के लिए प्लेयर पर खींचें|ग्राफ़िक्स को चिकना करें",
    }
)

extend(
    {
        "en": "Transparency|Jump to track",
        "ro": "Transparență|Caută în coada de redare",
        "de": "Transparenz|Zu Titel springen",
        "es": "Transparencia|Ir a la pista",
        "fr": "Transparence|Aller à la piste",
        "it": "Trasparenza|Vai al brano",
        "pt": "Transparência|Ir para a faixa",
        "ru": "Прозрачность|Перейти к треку",
        "zh": "透明度|跳转到曲目",
        "ja": "透明度|曲に移動",
        "ar": "الشفافية|الانتقال إلى مقطع",
        "hi": "पारदर्शिता|ट्रैक पर जाएँ",
    }
)

extend(
    {
        "en": "Layouts|Save layout|Replace layout|Delete layout",
        "ro": "Aranjamente|Salvează aranjamentul|Înlocuiește aranjamentul|Șterge aranjamentul",
        "de": "Anordnungen|Anordnung speichern|Anordnung ersetzen|Anordnung löschen",
        "es": "Diseños|Guardar diseño|Reemplazar diseño|Eliminar diseño",
        "fr": "Dispositions|Enregistrer la disposition|Remplacer la disposition|Supprimer la disposition",
        "it": "Disposizioni|Salva disposizione|Sostituisci disposizione|Elimina disposizione",
        "pt": "Disposições|Salvar disposição|Substituir disposição|Excluir disposição",
        "ru": "Раскладки|Сохранить раскладку|Заменить раскладку|Удалить раскладку",
        "zh": "布局|保存布局|替换布局|删除布局",
        "ja": "レイアウト|レイアウトを保存|レイアウトを置換|レイアウトを削除",
        "ar": "التخطيطات|حفظ التخطيط|استبدال التخطيط|حذف التخطيط",
        "hi": "लेआउट|लेआउट सहेजें|लेआउट बदलें|लेआउट मिटाएँ",
    }
)

extend(
    {
        "en": "Colors|Original colors|Frame|Background|Text|Accent",
        "ro": "Culori|Culori originale|Ramă|Fundal|Text|Accent",
        "de": "Farben|Originalfarben|Rahmen|Hintergrund|Text|Akzent",
        "es": "Colores|Colores originales|Marco|Fondo|Texto|Acento",
        "fr": "Couleurs|Couleurs d’origine|Cadre|Arrière-plan|Texte|Accent",
        "it": "Colori|Colori originali|Cornice|Sfondo|Testo|Accento",
        "pt": "Cores|Cores originais|Moldura|Fundo|Texto|Destaque",
        "ru": "Цвета|Исходные цвета|Рамка|Фон|Текст|Акцент",
        "zh": "颜色|原始颜色|边框|背景|文字|强调色",
        "ja": "色|元の色|枠|背景|テキスト|アクセント",
        "ar": "الألوان|الألوان الأصلية|الإطار|الخلفية|النص|التمييز",
        "hi": "रंग|मूल रंग|फ़्रेम|पृष्ठभूमि|पाठ|हाइलाइट",
    }
)


extend(
    {
        "en": "Align panels",
        "ro": "Aliniază panourile",
        "de": "Fenster ausrichten",
        "es": "Alinear paneles",
        "fr": "Aligner les panneaux",
        "it": "Allinea pannelli",
        "pt": "Alinhar painéis",
        "ru": "Выровнять панели",
        "zh": "对齐面板",
        "ja": "パネルを揃える",
        "ar": "محاذاة اللوحات",
        "hi": "पैनल संरेखित करें",
    }
)

extend(
    {
        "en": "Single click on tray icon (GNOME extension)|Sign out and back in to apply.",
        "ro": "Clic simplu pe pictogramă (extensie GNOME)|Deconectează-te și autentifică-te din nou pentru a aplica modificarea.",
        "de": "Einfachklick auf das Tray-Symbol (GNOME-Erweiterung)|Zum Anwenden ab- und wieder anmelden.",
        "es": "Un clic en el icono de la bandeja (extensión de GNOME)|Cierra la sesión y vuelve a entrar para aplicar el cambio.",
        "fr": "Clic simple sur l’icône du panneau (extension GNOME)|Déconnectez-vous puis reconnectez-vous pour appliquer ce changement.",
        "it": "Clic singolo sull’icona del pannello (estensione GNOME)|Esci e accedi di nuovo per applicare la modifica.",
        "pt": "Clique único no ícone da bandeja (extensão GNOME)|Termine a sessão e volte a entrar para aplicar a alteração.",
        "ru": "Один щелчок по значку в трее (расширение GNOME)|Для применения изменения выйдите из сеанса и войдите снова.",
        "zh": "单击托盘图标（GNOME 扩展）|注销后重新登录以应用更改。",
        "ja": "トレイアイコンをシングルクリック（GNOME 拡張機能）|変更を適用するにはログアウトしてから再度ログインしてください。",
        "ar": "نقرة واحدة على أيقونة اللوحة (امتداد جنوم)|سجّل الخروج ثم ادخل مجددًا لتطبيق التغيير.",
        "hi": "ट्रे आइकन पर एक क्लिक (GNOME एक्सटेंशन)|बदलाव लागू करने के लिए साइन आउट करके फिर से साइन इन करें।",
    }
)

extend(
    {
        "en": "Rating|Unrated|Which rating should be kept?|Missing track|Located file",
        "ro": "Evaluare|Fără evaluare|Ce evaluare vrei să păstrezi?|Piesa lipsă|Fișierul găsit",
        "de": "Bewertung|Unbewertet|Welche Bewertung soll erhalten bleiben?|Fehlender Titel|Gefundene Datei",
        "es": "Puntuación|Sin puntuar|¿Qué puntuación quieres conservar?|Pista perdida|Archivo localizado",
        "fr": "Note|Sans note|Quelle note conserver ?|Piste manquante|Fichier retrouvé",
        "it": "Valutazione|Senza valutazione|Quale valutazione vuoi mantenere?|Brano mancante|File trovato",
        "pt": "Classificação|Sem classificação|Que classificação pretende manter?|Faixa em falta|Ficheiro encontrado",
        "ru": "Оценка|Без оценки|Какую оценку сохранить?|Отсутствующий трек|Найденный файл",
        "zh": "评分|未评分|要保留哪个评分？|缺失的曲目|找到的文件",
        "ja": "評価|未評価|どちらの評価を残しますか？|見つからない曲|見つかったファイル",
        "ar": "التقييم|بلا تقييم|أي تقييم تريد الاحتفاظ به؟|المقطع المفقود|الملف الذي تم العثور عليه",
        "hi": "रेटिंग|कोई रेटिंग नहीं|कौन सी रेटिंग रखनी है?|गायब ट्रैक|मिली हुई फ़ाइल",
    }
)

extend(
    {
        "en": "Play count|Last played|Date added|Last updated|Remember local plays|Remember stream plays|Count a play after|Or after this much|Reset play statistics|Clear all play counts and last played dates?|Combine play counts?",
        "ro": "Redări|Ultima redare|Data adăugării|Ultima actualizare|Reține redările locale|Reține redările online|Numără redarea după|Sau după acest procent|Resetează statisticile de redare|Ștergi toate contoarele și datele ultimei redări?|Aduni numărul de redări?",
        "de": "Wiedergaben|Zuletzt gespielt|Hinzugefügt|Zuletzt aktualisiert|Lokale Wiedergaben merken|Stream-Wiedergaben merken|Wiedergabe zählen nach|Oder ab diesem Anteil|Wiedergabestatistik zurücksetzen|Alle Zähler und letzten Wiedergabezeiten löschen?|Wiedergabezähler addieren?",
        "es": "Reproducciones|Última reproducción|Fecha de adición|Última actualización|Recordar reproducciones locales|Recordar emisiones en línea|Contar tras|O al alcanzar|Restablecer estadísticas|¿Borrar todos los recuentos y fechas de última reproducción?|¿Sumar los recuentos?",
        "fr": "Lectures|Dernière lecture|Date d’ajout|Dernière mise à jour|Mémoriser les lectures locales|Mémoriser les flux écoutés|Compter après|Ou à partir de|Réinitialiser les statistiques|Effacer tous les compteurs et dates de dernière lecture ?|Additionner les lectures ?",
        "it": "Riproduzioni|Ultima riproduzione|Data di aggiunta|Ultimo aggiornamento|Ricorda riproduzioni locali|Ricorda riproduzioni in streaming|Conta dopo|Oppure al raggiungimento di|Azzera statistiche|Cancellare tutti i conteggi e le date di ultima riproduzione?|Sommare le riproduzioni?",
        "pt": "Reproduções|Última reprodução|Data de adição|Última atualização|Memorizar reproduções locais|Memorizar reproduções em linha|Contar após|Ou ao atingir|Repor estatísticas|Apagar todas as contagens e datas da última reprodução?|Somar as reproduções?",
        "ru": "Прослушивания|Последнее воспроизведение|Дата добавления|Дата обновления|Запоминать локальные файлы|Запоминать прослушанные потоки|Засчитывать через|Или после|Сбросить статистику|Очистить все счётчики и даты последнего воспроизведения?|Сложить счётчики?",
        "zh": "播放次数|上次播放|添加日期|上次更新|记录本地播放|记录流媒体播放|计入播放次数的时长|或播放比例|重置播放统计|清除所有播放次数和上次播放日期？|合并播放次数？",
        "ja": "再生回数|前回の再生|追加日|最終更新|ローカル再生を記録|ストリーム再生を記録|カウントする再生時間|または再生割合|再生統計をリセット|すべての再生回数と最終再生日時を消去しますか？|再生回数を合計しますか？",
        "ar": "مرات التشغيل|آخر تشغيل|تاريخ الإضافة|آخر تحديث|تذكر التشغيل المحلي|تذكر تشغيل البث|احتساب التشغيل بعد|أو بعد هذه النسبة|إعادة ضبط إحصائيات التشغيل|مسح جميع العدادات وتواريخ آخر تشغيل؟|جمع أعداد مرات التشغيل؟",
        "hi": "चलाने की गिनती|पिछली बार चला|जोड़ने की तारीख|पिछला अपडेट|स्थानीय प्लेबैक याद रखें|स्ट्रीम प्लेबैक याद रखें|इतने समय के बाद गिनें|या इतना चलने के बाद|प्लेबैक आँकड़े रीसेट करें|सभी गिनतियाँ और पिछली बार चलने की तारीखें मिटाएँ?|गिनतियाँ जोड़ें?",
    }
)

extend(
    {
        "en": "Add to library",
        "ro": "Adaugă în bibliotecă",
        "de": "Zur Bibliothek hinzufügen",
        "es": "Añadir a la biblioteca",
        "fr": "Ajouter à la bibliothèque",
        "it": "Aggiungi alla libreria",
        "pt": "Adicionar à biblioteca",
        "ru": "Добавить в медиатеку",
        "zh": "添加到媒体库",
        "ja": "ライブラリに追加",
        "ar": "إضافة إلى المكتبة",
        "hi": "लाइब्रेरी में जोड़ें",
    }
)

extend(
    {
        "en": "All media|Audio|Streams|All genres|All artists|All albums|Unknown|Checking media types",
        "ro": "Toate tipurile|Audio|Fluxuri|Toate genurile|Toți artiștii|Toate albumele|Necunoscut|Se verifică tipurile media",
        "de": "Alle Medien|Audio|Streams|Alle Genres|Alle Interpreten|Alle Alben|Unbekannt|Medientypen werden geprüft",
        "es": "Todo|Audio|Emisiones|Todos los géneros|Todos los artistas|Todos los álbumes|Desconocido|Comprobando tipos de contenido",
        "fr": "Tous les médias|Audio|Flux|Tous les genres|Tous les artistes|Tous les albums|Inconnu|Analyse des types de médias",
        "it": "Tutti i media|Audio|Flussi|Tutti i generi|Tutti gli artisti|Tutti gli album|Sconosciuto|Verifica dei tipi di file",
        "pt": "Todos os tipos|Áudio|Transmissões|Todos os géneros|Todos os artistas|Todos os álbuns|Desconhecido|A verificar os tipos de ficheiro",
        "ru": "Все типы|Аудио|Потоки|Все жанры|Все исполнители|Все альбомы|Неизвестно|Определение типов файлов",
        "zh": "所有媒体|音频|网络流|所有流派|所有艺人|所有专辑|未知|正在检查媒体类型",
        "ja": "すべてのメディア|オーディオ|ストリーム|すべてのジャンル|すべてのアーティスト|すべてのアルバム|不明|メディアの種類を確認中",
        "ar": "كل الوسائط|صوت|بث|كل الأنواع|كل الفنانين|كل الألبومات|غير معروف|جارٍ فحص أنواع الوسائط",
        "hi": "सभी मीडिया|ऑडियो|स्ट्रीम|सभी शैलियाँ|सभी कलाकार|सभी एल्बम|अज्ञात|मीडिया प्रकार की जाँच जारी है",
    }
)

extend(
    {
        "en": "Smart Views|New Smart View|Edit Smart View|Delete Smart View|Save a copy|Play results|Most played|Recently added|Never played|Recently played|Liked but overlooked|Library order|Descending",
        "ro": "Vizualizări inteligente|Vizualizare inteligentă nouă|Editează vizualizarea inteligentă|Șterge vizualizarea inteligentă|Salvează o copie|Redă rezultatele|Cele mai ascultate|Adăugate recent|Niciodată redate|Redate recent|Apreciate, dar uitate|Ordinea din bibliotecă|Descrescător",
        "de": "Intelligente Ansichten|Neue intelligente Ansicht|Intelligente Ansicht bearbeiten|Intelligente Ansicht löschen|Kopie speichern|Ergebnisse abspielen|Meistgespielt|Zuletzt hinzugefügt|Nie gespielt|Zuletzt gespielt|Beliebt, aber vergessen|Bibliotheksreihenfolge|Absteigend",
        "es": "Vistas inteligentes|Nueva vista inteligente|Editar vista inteligente|Eliminar vista inteligente|Guardar una copia|Reproducir resultados|Más reproducidos|Añadidos recientemente|Nunca reproducidos|Reproducidos recientemente|Favoritos olvidados|Orden de la biblioteca|Descendente",
        "fr": "Vues intelligentes|Nouvelle vue intelligente|Modifier la vue intelligente|Supprimer la vue intelligente|Enregistrer une copie|Lire les résultats|Les plus écoutés|Ajouts récents|Jamais lus|Lus récemment|Appréciés mais oubliés|Ordre de la bibliothèque|Décroissant",
        "it": "Viste intelligenti|Nuova vista intelligente|Modifica vista intelligente|Elimina vista intelligente|Salva una copia|Riproduci risultati|Più ascoltati|Aggiunti di recente|Mai riprodotti|Ascoltati di recente|Apprezzati ma dimenticati|Ordine della raccolta|Decrescente",
        "pt": "Vistas inteligentes|Nova vista inteligente|Editar vista inteligente|Eliminar vista inteligente|Guardar uma cópia|Reproduzir resultados|Mais ouvidos|Adicionados recentemente|Nunca reproduzidos|Ouvidos recentemente|Apreciados mas esquecidos|Ordem da biblioteca|Decrescente",
        "ru": "Умные подборки|Новая умная подборка|Изменить умную подборку|Удалить умную подборку|Сохранить копию|Воспроизвести результаты|Самые популярные|Недавно добавленные|Ещё не звучали|Недавно звучали|Любимые, но забытые|Порядок медиатеки|По убыванию",
        "zh": "智能视图|新建智能视图|编辑智能视图|删除智能视图|保存副本|播放结果|播放最多|最近添加|从未播放|最近播放|喜爱但被遗忘|媒体库顺序|降序",
        "ja": "スマートビュー|スマートビューの作成|スマートビューの編集|スマートビューの削除|コピーを保存|結果を再生|再生回数の多い曲|最近追加した曲|未再生の曲|最近再生した曲|高評価でしばらく聴いていない曲|ライブラリの順番|降順",
        "ar": "عروض ذكية|عرض ذكي جديد|تعديل العرض الذكي|حذف العرض الذكي|حفظ نسخة|تشغيل النتائج|الأكثر تشغيلًا|المضافة مؤخرًا|لم تُشغّل من قبل|المشغلة مؤخرًا|محبوبة ومنسيّة|ترتيب المكتبة|تنازلي",
        "hi": "स्मार्ट व्यू|नया स्मार्ट व्यू|स्मार्ट व्यू बदलें|स्मार्ट व्यू हटाएँ|एक प्रति सहेजें|नतीजे चलाएँ|सबसे ज़्यादा सुने गए|हाल ही में जोड़े गए|कभी नहीं चलाए गए|हाल ही में सुने गए|पसंदीदा पर भूले हुए|लाइब्रेरी का क्रम|घटता क्रम",
    }
)

extend(
    {
        "en": "Path|Year|Field|Condition|Value|Invalid value|Groups|Rules|Match all|Match any|Not|Exclude group|Add group|Remove group|Add rule|Remove rule",
        "ro": "Cale|An|Câmp|Condiție|Valoare|Valoare nevalidă|Grupuri|Reguli|Toate|Oricare|Nu|Exclude grupul|Adaugă grup|Elimină grupul|Adaugă regulă|Elimină regula",
        "de": "Pfad|Jahr|Feld|Bedingung|Wert|Ungültiger Wert|Gruppen|Regeln|Alle erfüllen|Eine erfüllen|Nicht|Gruppe ausschließen|Gruppe hinzufügen|Gruppe entfernen|Regel hinzufügen|Regel entfernen",
        "es": "Ruta|Año|Campo|Condición|Valor|Valor no válido|Grupos|Reglas|Cumplir todas|Cumplir alguna|No|Excluir grupo|Añadir grupo|Quitar grupo|Añadir regla|Quitar regla",
        "fr": "Chemin|Année|Champ|Condition|Valeur|Valeur incorrecte|Groupes|Règles|Tout vérifier|Au moins un|Non|Exclure le groupe|Ajouter un groupe|Retirer le groupe|Ajouter une règle|Retirer la règle",
        "it": "Percorso|Anno|Campo|Condizione|Valore|Valore non valido|Gruppi|Regole|Tutti|Almeno uno|Non|Escludi gruppo|Aggiungi gruppo|Rimuovi gruppo|Aggiungi regola|Rimuovi regola",
        "pt": "Caminho|Ano|Campo|Condição|Valor|Valor inválido|Grupos|Regras|Todas|Qualquer uma|Não|Excluir grupo|Adicionar grupo|Remover grupo|Adicionar regra|Remover regra",
        "ru": "Путь|Год|Поле|Условие|Значение|Недопустимое значение|Группы|Правила|Все условия|Любое условие|Не|Исключить группу|Добавить группу|Удалить группу|Добавить правило|Удалить правило",
        "zh": "路径|年份|字段|条件|值|无效值|分组|规则|全部匹配|任意匹配|非|排除分组|添加分组|移除分组|添加规则|移除规则",
        "ja": "パス|年|項目|条件|値|無効な値|グループ|ルール|すべてに一致|いずれかに一致|否定|グループを除外|グループを追加|グループを削除|ルールを追加|ルールを削除",
        "ar": "المسار|السنة|الحقل|الشرط|القيمة|قيمة غير صالحة|المجموعات|القواعد|مطابقة الكل|مطابقة أيّ منها|ليس|استبعاد المجموعة|إضافة مجموعة|إزالة المجموعة|إضافة قاعدة|إزالة القاعدة",
        "hi": "पथ|वर्ष|फ़ील्ड|शर्त|मान|अमान्य मान|समूह|नियम|सभी मिलें|कोई भी मिले|नहीं|समूह हटाकर देखें|समूह जोड़ें|समूह हटाएँ|नियम जोड़ें|नियम हटाएँ",
    }
)

extend(
    {
        "en": "Contains|Equals|Starts with|Ends with|Is empty|In the last (days)|Older than (days)|On date|Before date|After date",
        "ro": "Conține|Este egal cu|Începe cu|Se termină cu|Este gol|În ultimele (zile)|Mai vechi de (zile)|La data|Înainte de data|După data",
        "de": "Enthält|Ist gleich|Beginnt mit|Endet mit|Ist leer|In den letzten Tagen|Älter als (Tage)|Am Datum|Vor dem Datum|Nach dem Datum",
        "es": "Contiene|Es igual a|Empieza por|Termina en|Está vacío|En los últimos (días)|Hace más de (días)|En la fecha|Antes de la fecha|Después de la fecha",
        "fr": "Contient|Est égal à|Commence par|Se termine par|Est vide|Depuis (jours)|Plus ancien que (jours)|À la date|Avant la date|Après la date",
        "it": "Contiene|È uguale a|Inizia con|Finisce con|È vuoto|Ultimi (giorni)|Più vecchio di (giorni)|In data|Prima del|Dopo il",
        "pt": "Contém|Igual a|Começa com|Termina com|Está vazio|Nos últimos (dias)|Há mais de (dias)|Na data|Antes da data|Depois da data",
        "ru": "Содержит|Равно|Начинается с|Заканчивается на|Пусто|За последние (дней)|Старше (дней)|В день|До даты|После даты",
        "zh": "包含|等于|开头为|结尾为|为空|最近几天|早于几天前|日期为|早于日期|晚于日期",
        "ja": "含む|等しい|で始まる|で終わる|空白|過去（日数）|指定日数より前|指定日|指定日より前|指定日より後",
        "ar": "يحتوي على|يساوي|يبدأ بـ|ينتهي بـ|فارغ|خلال آخر (أيام)|أقدم من (أيام)|في تاريخ|قبل تاريخ|بعد تاريخ",
        "hi": "शामिल है|बराबर है|से शुरू होता है|से खत्म होता है|खाली है|पिछले (दिनों) में|से पुराना (दिन)|इस तारीख को|तारीख से पहले|तारीख के बाद",
    }
)

extend(
    {
        "en": "Watched folders|Change folder|Stop watching|Rescan on startup|Rescan interval (minutes)|Rescan now|Cancel scan|Close|Review missing files|Remove from library|Files and playlists stay intact.",
        "ro": "Foldere monitorizate|Schimbă folderul|Oprește monitorizarea|Rescanează la pornire|Interval de rescanare (minute)|Rescanează acum|Anulează scanarea|Închide|Verifică fișierele lipsă|Elimină din bibliotecă|Fișierele și listele de redare rămân intacte.",
        "de": "Überwachte Ordner|Ordner ändern|Überwachung beenden|Beim Start neu einlesen|Intervall (Minuten)|Jetzt neu einlesen|Scan abbrechen|Schließen|Fehlende Dateien prüfen|Aus Bibliothek entfernen|Dateien und Wiedergabelisten bleiben erhalten.",
        "es": "Carpetas supervisadas|Cambiar carpeta|Dejar de supervisar|Volver a explorar al iniciar|Intervalo de exploración (minutos)|Explorar ahora|Cancelar exploración|Cerrar|Revisar archivos ausentes|Quitar de la biblioteca|Los archivos y las listas se conservan.",
        "fr": "Dossiers surveillés|Changer de dossier|Arrêter la surveillance|Analyser au démarrage|Intervalle d’analyse (minutes)|Analyser maintenant|Annuler l’analyse|Fermer|Vérifier les fichiers absents|Retirer de la bibliothèque|Les fichiers et les listes de lecture sont conservés.",
        "it": "Cartelle monitorate|Cambia cartella|Interrompi monitoraggio|Analizza all’avvio|Intervallo di scansione (minuti)|Analizza ora|Annulla scansione|Chiudi|Controlla i file mancanti|Rimuovi dalla raccolta|I file e le playlist restano invariati.",
        "pt": "Pastas monitorizadas|Alterar pasta|Parar monitorização|Analisar ao iniciar|Intervalo de análise (minutos)|Analisar agora|Cancelar análise|Fechar|Rever ficheiros em falta|Remover da biblioteca|Os ficheiros e as listas são preservados.",
        "ru": "Отслеживаемые папки|Сменить папку|Не отслеживать|Сканировать при запуске|Интервал сканирования (минуты)|Сканировать сейчас|Отменить сканирование|Закрыть|Проверить отсутствующие файлы|Убрать из медиатеки|Файлы и плейлисты сохранятся.",
        "zh": "监视文件夹|更改文件夹|停止监视|启动时重新扫描|重新扫描间隔（分钟）|立即扫描|取消扫描|关闭|检查缺失文件|从媒体库移除|文件和播放列表保持不变。",
        "ja": "監視フォルダー|フォルダーを変更|監視を停止|起動時に再スキャン|再スキャンの間隔（分）|今すぐ再スキャン|スキャンを中止|閉じる|見つからないファイルの確認|ライブラリから削除|ファイルとプレイリストは変更されません。",
        "ar": "المجلدات المراقبة|تغيير المجلد|إيقاف المراقبة|إعادة الفحص عند بدء التشغيل|فترة إعادة الفحص (بالدقائق)|إعادة الفحص الآن|إلغاء الفحص|إغلاق|مراجعة الملفات المفقودة|إزالة من المكتبة|تبقى الملفات وقوائم التشغيل سليمة.",
        "hi": "निगरानी वाले फ़ोल्डर|फ़ोल्डर बदलें|निगरानी रोकें|शुरू होने पर फिर स्कैन करें|स्कैन का अंतराल (मिनट)|अभी स्कैन करें|स्कैन रद्द करें|बंद करें|गायब फ़ाइलें जाँचें|लाइब्रेरी से हटाएँ|फ़ाइलें और प्लेलिस्ट जस की तस रहेंगी।",
    }
)

extend(
    {
        "en": "Folder already watched|Folder unavailable|Waiting for library|Scanning|Scan complete|Scan incomplete|Scan cancelled|Added|Updated|Missing|Removed",
        "ro": "Folder deja monitorizat|Folder indisponibil|Se așteaptă biblioteca|Se scanează|Scanare terminată|Scanare incompletă|Scanare anulată|Adăugate|Actualizate|Lipsă|Eliminate",
        "de": "Ordner wird bereits überwacht|Ordner nicht verfügbar|Warte auf Bibliothek|Einlesen|Scan abgeschlossen|Scan unvollständig|Scan abgebrochen|Hinzugefügt|Aktualisiert|Fehlend|Entfernt",
        "es": "Carpeta ya supervisada|Carpeta no disponible|Esperando a la biblioteca|Explorando|Exploración finalizada|Exploración incompleta|Exploración cancelada|Añadidos|Actualizados|Ausentes|Quitados",
        "fr": "Dossier déjà surveillé|Dossier indisponible|En attente de la bibliothèque|Analyse en cours|Analyse terminée|Analyse incomplète|Analyse annulée|Ajoutés|Mis à jour|Absents|Retirés",
        "it": "Cartella già monitorata|Cartella non disponibile|In attesa della raccolta|Scansione in corso|Scansione completata|Scansione incompleta|Scansione annullata|Aggiunti|Aggiornati|Mancanti|Rimossi",
        "pt": "Pasta já monitorizada|Pasta indisponível|A aguardar a biblioteca|A analisar|Análise concluída|Análise incompleta|Análise cancelada|Adicionados|Atualizados|Em falta|Removidos",
        "ru": "Папка уже отслеживается|Папка недоступна|Ожидание медиатеки|Сканирование|Сканирование завершено|Неполное сканирование|Сканирование отменено|Добавлено|Обновлено|Отсутствует|Убрано",
        "zh": "文件夹已在监视中|文件夹不可用|正在等待媒体库|正在扫描|扫描完成|扫描未完成|扫描已取消|已添加|已更新|缺失|已移除",
        "ja": "監視中のフォルダーです|フォルダーが利用できません|ライブラリを待機中|スキャン中|スキャン完了|スキャン未完了|スキャンを中止しました|追加|更新|不明|削除",
        "ar": "المجلد قيد المراقبة بالفعل|المجلد غير متاح|في انتظار المكتبة|جارٍ الفحص|اكتمل الفحص|الفحص غير مكتمل|أُلغي الفحص|تمت الإضافة|تم التحديث|مفقود|تمت الإزالة",
        "hi": "फ़ोल्डर पहले से निगरानी में है|फ़ोल्डर उपलब्ध नहीं है|लाइब्रेरी की प्रतीक्षा है|स्कैन जारी है|स्कैन पूरा हुआ|स्कैन अधूरा है|स्कैन रद्द हुआ|जोड़े गए|बदले गए|गायब|हटाए गए",
    }
)

extend(
    {
        "en": "Module scale|Follow player scale|Automatic|On screen|Keep size when docking|Snap distance",
        "ro": "Scara modulelor|Urmează scara playerului|Automat|Pe ecran|Păstrează dimensiunea la alipire|Distanță de alipire",
        "de": "Modulgröße|Skalierung des Players übernehmen|Automatisch|Auf dem Bildschirm|Größe beim Andocken beibehalten|Einrastabstand",
        "es": "Escala de los módulos|Usar la escala del reproductor|Automática|En pantalla|Conservar el tamaño al acoplar|Distancia de ajuste",
        "fr": "Échelle des modules|Suivre l’échelle du lecteur|Automatique|À l’écran|Conserver la taille à l’ancrage|Distance d’accrochage",
        "it": "Scala dei moduli|Usa la scala del lettore|Automatica|Sullo schermo|Mantieni le dimensioni all’aggancio|Distanza di aggancio",
        "pt": "Escala dos módulos|Usar a escala do leitor|Automática|No ecrã|Manter o tamanho ao acoplar|Distância de encaixe",
        "ru": "Масштаб модулей|Как у проигрывателя|Автоматически|На экране|Сохранять размер при стыковке|Расстояние привязки",
        "zh": "模块缩放|跟随播放器缩放|自动|屏幕显示|停靠时保持大小|吸附距离",
        "ja": "モジュールの倍率|プレーヤーの倍率に合わせる|自動|画面上の倍率|ドッキング時にサイズを維持|スナップ距離",
        "ar": "حجم الوحدات|اتّباع مقياس المشغّل|تلقائي|على الشاشة|الاحتفاظ بالحجم عند الإرساء|مسافة الالتصاق",
        "hi": "मॉड्यूल का स्केल|प्लेयर का स्केल अपनाएँ|स्वचालित|स्क्रीन पर|डॉक करते समय आकार बनाए रखें|स्नैप की दूरी",
    }
)


extend(
    {
        "en": "Always on top",
        "ro": "Mereu deasupra",
        "de": "Immer im Vordergrund",
        "es": "Siempre encima",
        "fr": "Toujours au premier plan",
        "it": "Sempre in primo piano",
        "pt": "Sempre em primeiro plano",
        "ru": "Поверх всех окон",
        "zh": "始终置顶",
        "ja": "常に手前に表示",
        "ar": "دائمًا في المقدمة",
        "hi": "हमेशा ऊपर रखें",
    }
)


extend(
    {
        "en": "Extend track selection",
        "ro": "Extinde selecția de piese",
        "de": "Titelauswahl erweitern",
        "es": "Ampliar la selección de pistas",
        "fr": "Étendre la sélection de pistes",
        "it": "Estendi la selezione dei brani",
        "pt": "Ampliar a seleção de faixas",
        "ru": "Расширить выделение треков",
        "zh": "扩展曲目选择",
        "ja": "曲の選択範囲を広げる",
        "ar": "توسيع نطاق تحديد المقاطع",
        "hi": "ट्रैक का चयन बढ़ाएँ",
    }
)


extend(
    {
        "en": "Drag from blank areas|Dim inactive titles",
        "ro": "Trage din zonele libere|Estompează titlurile inactive",
        "de": "An freien Flächen ziehen|Inaktive Titel abdunkeln",
        "es": "Arrastrar desde zonas vacías|Atenuar títulos inactivos",
        "fr": "Déplacer depuis les zones vides|Atténuer les titres inactifs",
        "it": "Trascina dalle aree vuote|Attenua i titoli inattivi",
        "pt": "Arrastar a partir de áreas vazias|Atenuar títulos inativos",
        "ru": "Перетаскивать за пустые области|Затемнять неактивные заголовки",
        "zh": "从空白区域拖动|调暗非活动标题",
        "ja": "空白部分をドラッグして移動|非アクティブなタイトルを暗くする",
        "ar": "السحب من المساحات الفارغة|تعتيم العناوين غير النشطة",
        "hi": "खाली जगह से खींचें|निष्क्रिय शीर्षक धुंधले करें",
    }
)


extend(
    {
        "en": "Classic controls|Always show shortcut bar|Show tooltips|Show track number in title|Open playlist menus on press",
        "ro": "Comenzi clasice|Afișează mereu bara de scurtături|Afișează indicii|Arată numărul piesei în titlu|Deschide meniurile playlistului la apăsare",
        "de": "Klassische Bedienelemente|Kurzbefehlsleiste immer anzeigen|Kurzinfos anzeigen|Titelnummer anzeigen|Playlist-Menüs beim Drücken öffnen",
        "es": "Controles clásicos|Mostrar siempre la barra de accesos directos|Mostrar ayudas|Mostrar el número de pista en el título|Abrir los menús de la lista al pulsar",
        "fr": "Commandes classiques|Toujours afficher la barre de raccourcis|Afficher les infobulles|Afficher le numéro de piste dans le titre|Ouvrir les menus de la liste dès l’appui",
        "it": "Controlli classici|Mostra sempre la barra delle scorciatoie|Mostra suggerimenti|Mostra il numero del brano nel titolo|Apri i menu della playlist alla pressione",
        "pt": "Controlos clássicos|Mostrar sempre a barra de atalhos|Mostrar dicas|Mostrar o número da faixa no título|Abrir os menus da lista ao premir",
        "ru": "Классические элементы управления|Всегда показывать панель команд|Показывать подсказки|Номер трека в заголовке|Открывать меню плейлиста при нажатии",
        "zh": "经典控件|始终显示快捷栏|显示工具提示|在标题中显示曲目编号|按下时打开播放列表菜单",
        "ja": "クラシック操作|ショートカットバーを常に表示|ツールチップを表示|タイトルに曲番号を表示|押したときにプレイリストのメニューを開く",
        "ar": "عناصر التحكم الكلاسيكية|عرض شريط الاختصارات دائمًا|عرض التلميحات|عرض رقم المقطع في العنوان|فتح قوائم التشغيل عند الضغط",
        "hi": "क्लासिक नियंत्रण|शॉर्टकट बार हमेशा दिखाएँ|टूलटिप दिखाएँ|शीर्षक में ट्रैक नंबर दिखाएँ|दबाते ही प्लेलिस्ट मेन्यू खोलें",
    }
)

extend(
    {
        "en": "Browse presets|My presets|Bass and treble|Rock and blues|Dance and electronic|Pop and rhythm|Jazz and live music|Voice and film|Speakers and headphones",
        "ro": "Răsfoiește presetările|Presetările mele|Bas și înalte|Rock și blues|Dance și electronică|Pop și ritm|Jazz și muzică live|Voce și film|Boxe și căști",
        "de": "Presets durchsuchen|Meine Presets|Bässe und Höhen|Rock und Blues|Dance und Elektro|Pop und Rhythmus|Jazz und Livemusik|Stimme und Film|Lautsprecher und Kopfhörer",
        "es": "Explorar preajustes|Mis preajustes|Graves y agudos|Rock y blues|Dance y electrónica|Pop y ritmo|Jazz y música en directo|Voz y cine|Altavoces y auriculares",
        "fr": "Parcourir les préréglages|Mes préréglages|Graves et aigus|Rock et blues|Dance et électro|Pop et rythme|Jazz et concerts|Voix et cinéma|Enceintes et casques",
        "it": "Sfoglia preimpostazioni|Le mie preimpostazioni|Bassi e alti|Rock e blues|Dance ed elettronica|Pop e ritmo|Jazz e musica dal vivo|Voce e cinema|Altoparlanti e cuffie",
        "pt": "Explorar predefinições|Minhas predefinições|Graves e agudos|Rock e blues|Dance e eletrônica|Pop e ritmo|Jazz e música ao vivo|Voz e cinema|Alto-falantes e fones",
        "ru": "Обзор настроек эквалайзера|Мои настройки|Низкие и высокие частоты|Рок и блюз|Танцевальная и электронная|Поп и ритм|Джаз и концерты|Голос и кино|Колонки и наушники",
        "zh": "浏览预设|我的预设|低音和高音|摇滚和蓝调|舞曲和电子乐|流行和节奏|爵士和现场音乐|人声和电影|扬声器和耳机",
        "ja": "プリセットを探す|マイプリセット|低音と高音|ロックとブルース|ダンスとエレクトロニック|ポップとリズム|ジャズとライブ|音声と映画|スピーカーとヘッドホン",
        "ar": "استعراض الإعدادات المسبقة|إعداداتي المسبقة|الجهير والحدة|الروك والبلوز|الموسيقى الراقصة والإلكترونية|البوب والإيقاع|الجاز والحفلات|الصوت والأفلام|مكبرات الصوت وسماعات الرأس",
        "hi": "प्रीसेट देखें|मेरे प्रीसेट|बास और ट्रेबल|रॉक और ब्लूज़|डांस और इलेक्ट्रॉनिक|पॉप और रिदम|जैज़ और लाइव संगीत|आवाज़ और फ़िल्म|स्पीकर और हेडफ़ोन",
    }
)

extend(
    {
        "en": "Requests|Request|Remove request|Show in playlist|No requests|Use Q for requests instead of Play next|Middle-click to toggle requests|Keep matching requests when replacing the playlist|Alt+click",
        "ro": "Cereri|Solicită piesa|Retrage cererea|Arată în lista de redare|Nicio cerere|Folosește Q pentru cereri în loc de „Redă după piesa curentă”|Adaugă sau retrage o cerere cu clic pe butonul din mijloc|La înlocuirea listei, păstrează cererile pentru piesele regăsite|Alt+clic",
        "de": "Musikwünsche|Titel wünschen|Wunsch entfernen|In Playlist anzeigen|Keine Musikwünsche|Q für Musikwünsche statt für „Als Nächstes spielen“ verwenden|Mit Mittelklick Wünsche hinzufügen oder entfernen|Beim Ersetzen der Playlist passende Musikwünsche behalten|Alt+Klick",
        "es": "Peticiones|Pedir pista|Retirar petición|Mostrar en la lista|Sin peticiones|Usar Q para peticiones en vez de «Reproducir después»|Añadir o retirar peticiones con el botón central|Conservar las peticiones coincidentes al sustituir la lista|Alt+clic",
        "fr": "Demandes|Demander|Retirer la demande|Afficher dans la liste|Aucune demande|Utiliser Q pour les demandes au lieu de « Lire ensuite »|Ajouter ou retirer une demande avec le clic du milieu|Conserver les demandes correspondantes au remplacement de la liste|Alt+clic",
        "it": "Richieste|Richiedi|Ritira richiesta|Mostra nella playlist|Nessuna richiesta|Usa Q per le richieste invece di «Riproduci dopo»|Aggiungi o ritira una richiesta con il clic centrale|Mantieni le richieste corrispondenti quando sostituisci la playlist|Alt+clic",
        "pt": "Pedidos|Pedir faixa|Retirar pedido|Mostrar na lista|Sem pedidos|Usar Q para pedidos em vez de «Reproduzir a seguir»|Adicionar ou retirar pedidos com o botão central|Manter os pedidos correspondentes ao substituir a lista|Alt+clique",
        "ru": "Заявки|Заказать трек|Снять заявку|Показать в плейлисте|Заявок нет|Использовать Q для заявок вместо «Играть следующим»|Добавлять и снимать заявки средней кнопкой мыши|При замене плейлиста сохранять заявки на совпавшие треки|Alt+щелчок",
        "zh": "点播列表|点播|取消点播|在播放列表中显示|暂无点播|将 Q 键用于点播，替代“下一首播放”|单击鼠标中键点播或取消点播|替换播放列表时保留仍能匹配的点播曲目|Alt+单击",
        "ja": "リクエスト一覧|リクエスト|取り消す|プレイリストで表示|リクエストなし|Q キーを「次に再生」からリクエストに変更|中クリックでリクエストを追加・解除|プレイリストの入れ替え時に一致する曲のリクエストを維持|Alt+クリック",
        "ar": "الطلبات|اطلب المقطع|إلغاء الطلب|عرض في قائمة التشغيل|لا توجد طلبات|استخدام Q للطلبات بدلًا من «تشغيل تالياً»|إضافة الطلب أو إلغاؤه بزر الفأرة الأوسط|الاحتفاظ بالطلبات المطابقة عند استبدال قائمة التشغيل|Alt+نقرة",
        "hi": "फ़रमाइशें|फ़रमाइश करें|फ़रमाइश हटाएँ|प्लेलिस्ट में दिखाएँ|कोई फ़रमाइश नहीं|Q को “इसके बाद चलाएँ” की जगह फ़रमाइशों के लिए इस्तेमाल करें|माउस के बीच वाले बटन से फ़रमाइश जोड़ें या हटाएँ|प्लेलिस्ट बदलते समय मेल खाने वाली फ़रमाइशें रखें|Alt+क्लिक",
    }
)

extend(
    {
        "en": "Review duplicates|Current track|Removing the current track stops playback.|Only checked rows will be removed. Files stay on disk.|First occurrence|Select none|Refresh metadata|Skipped",
        "ro": "Verifică duplicatele|Piesa curentă|Eliminarea piesei curente oprește redarea.|Se elimină doar rândurile bifate. Fișierele rămân pe disc.|Prima apariție|Deselectează tot|Reîncarcă metadatele|Omise",
        "de": "Duplikate prüfen|Aktueller Titel|Das Entfernen des aktuellen Titels stoppt die Wiedergabe.|Nur angekreuzte Zeilen werden entfernt. Die Dateien bleiben auf dem Datenträger.|Erster Eintrag|Auswahl aufheben|Metadaten aktualisieren|Übersprungen",
        "es": "Revisar duplicados|Pista actual|Al quitar la pista actual se detendrá la reproducción.|Solo se quitarán las filas marcadas. Los archivos permanecerán en el disco.|Primera aparición|Deseleccionar todo|Actualizar metadatos|Omitidos",
        "fr": "Vérifier les doublons|Piste en cours|Retirer la piste en cours arrête la lecture.|Seules les lignes cochées seront retirées. Les fichiers resteront sur le disque.|Première occurrence|Tout désélectionner|Actualiser les métadonnées|Ignorés",
        "it": "Esamina duplicati|Traccia corrente|Rimuovere la traccia corrente interrompe la riproduzione.|Verranno rimosse solo le righe spuntate. I file resteranno sul disco.|Prima occorrenza|Deseleziona tutto|Aggiorna metadati|Ignorati",
        "pt": "Rever duplicados|Faixa atual|Remover a faixa atual interrompe a reprodução.|Só serão removidas as linhas marcadas. Os ficheiros permanecem no disco.|Primeira ocorrência|Desmarcar tudo|Atualizar metadados|Ignorados",
        "ru": "Проверить дубликаты|Текущий трек|При удалении текущего трека воспроизведение остановится.|Будут убраны только отмеченные строки. Файлы останутся на диске.|Первое вхождение|Снять выделение|Обновить метаданные|Пропущено",
        "zh": "检查重复项|当前曲目|移除当前曲目会停止播放。|只会移除勾选的行。磁盘上的文件将保留。|首次出现|取消全选|刷新元数据|已跳过",
        "ja": "重複を確認|現在の曲|現在の曲を削除すると再生が停止します。|チェックした行だけを削除します。ディスク上のファイルは残ります。|最初の項目|すべて選択解除|メタデータを更新|スキップ済み",
        "ar": "مراجعة التكرارات|المقطع الحالي|تؤدي إزالة المقطع الحالي إلى إيقاف التشغيل.|ستُزال الصفوف المحددة فقط. ستبقى الملفات على القرص.|أول ظهور|إلغاء تحديد الكل|تحديث البيانات الوصفية|تم التخطي",
        "hi": "डुप्लिकेट जाँचें|मौजूदा ट्रैक|मौजूदा ट्रैक हटाने पर प्लेबैक रुक जाएगा।|सिर्फ़ चिह्नित पंक्तियाँ हटेंगी। फ़ाइलें डिस्क पर रहेंगी।|पहली बार|सभी का चयन हटाएँ|मेटाडेटा ताज़ा करें|छोड़े गए",
    }
)

extend(
    {
        "en": "Edit entry|Display title|Path or URL|Sort by|Filename|Folder and filename|Toggle request|Leave the title blank to use the file tags.|Invalid path or URL|Changing the current path stops playback.",
        "ro": "Editează intrarea|Titlu afișat|Cale sau URL|Sortează după|Nume fișier|Dosar și nume fișier|Adaugă sau retrage cererea|Lasă titlul necompletat pentru a folosi etichetele fișierului.|Cale sau URL nevalid|Schimbarea căii piesei curente oprește redarea.",
        "de": "Eintrag bearbeiten|Anzeigetitel|Pfad oder URL|Sortieren nach|Dateiname|Ordner und Dateiname|Wunsch hinzufügen oder entfernen|Titel leer lassen, um die Tags der Datei zu verwenden.|Ungültiger Pfad oder ungültige URL|Wenn Sie den Pfad des aktuellen Titels ändern, wird die Wiedergabe gestoppt.",
        "es": "Editar entrada|Título mostrado|Ruta o URL|Ordenar por|Nombre de archivo|Carpeta y nombre de archivo|Añadir o retirar petición|Deja el título en blanco para usar las etiquetas del archivo.|Ruta o URL no válida|Cambiar la ruta de la pista actual detendrá la reproducción.",
        "fr": "Modifier l’entrée|Titre affiché|Chemin ou URL|Trier par|Nom du fichier|Dossier et nom du fichier|Ajouter ou retirer une demande|Laissez le titre vide pour utiliser les balises du fichier.|Chemin ou URL non valide|Modifier le chemin de la piste en cours arrête la lecture.",
        "it": "Modifica voce|Titolo visualizzato|Percorso o URL|Ordina per|Nome file|Cartella e nome file|Aggiungi o ritira richiesta|Lascia il titolo vuoto per usare i tag del file.|Percorso o URL non valido|Cambiare il percorso della traccia corrente interrompe la riproduzione.",
        "pt": "Editar entrada|Título apresentado|Caminho ou URL|Ordenar por|Nome do ficheiro|Pasta e nome do ficheiro|Adicionar ou retirar pedido|Deixe o título em branco para usar as etiquetas do ficheiro.|Caminho ou URL inválido|Alterar o caminho da faixa atual interrompe a reprodução.",
        "ru": "Изменить запись|Отображаемое название|Путь или URL|Сортировать по|Имя файла|Папка и имя файла|Добавить или снять заявку|Оставьте название пустым, чтобы использовать теги файла.|Недопустимый путь или URL|При изменении пути к текущему треку воспроизведение остановится.",
        "zh": "编辑条目|显示标题|路径或网址|排序方式|文件名|文件夹和文件名|点播或取消点播|将标题留空以使用文件标签。|路径或网址无效|更改当前曲目的路径会停止播放。",
        "ja": "項目を編集|表示タイトル|パスまたは URL|並べ替え|ファイル名|フォルダーとファイル名|リクエストを追加・解除|ファイルのタグを使用するには、タイトルを空欄にしてください。|パスまたは URL が無効です|現在の曲のパスを変更すると再生が停止します。",
        "ar": "تعديل الإدخال|العنوان المعروض|المسار أو الرابط|ترتيب حسب|اسم الملف|المجلد واسم الملف|إضافة الطلب أو إلغاؤه|اترك العنوان فارغًا لاستخدام وسوم الملف.|المسار أو الرابط غير صالح|يؤدي تغيير مسار المقطع الحالي إلى إيقاف التشغيل.",
        "hi": "प्रविष्टि संपादित करें|दिखाया जाने वाला शीर्षक|पथ या URL|इसके अनुसार क्रम लगाएँ|फ़ाइल का नाम|फ़ोल्डर और फ़ाइल का नाम|फ़रमाइश जोड़ें या हटाएँ|फ़ाइल के टैग इस्तेमाल करने के लिए शीर्षक खाली छोड़ें।|पथ या URL अमान्य है|मौजूदा ट्रैक का पथ बदलने पर प्लेबैक रुक जाएगा।",
    }
)

extend(
    {
        "en": "Main window|Manage skins|Skin folder|Default folder|Import copy|Managed copy|External file|Author|Description|Use skin|Remove this managed copy?|Name already in use|Invalid name",
        "ro": "Fereastra principală|Gestionează skinurile|Dosar cu skinuri|Dosar implicit|Importă o copie|Copie gestionată|Fișier extern|Autor|Descriere|Aplică skinul|Elimini această copie gestionată de player?|Numele este deja folosit|Nume nevalid",
        "de": "Hauptfenster|Skins verwalten|Skin-Ordner|Standardordner|Kopie importieren|Verwaltete Kopie|Externe Datei|Autor|Beschreibung|Skin verwenden|Diese verwaltete Kopie entfernen?|Name bereits vergeben|Ungültiger Name",
        "es": "Ventana principal|Gestionar máscaras|Carpeta de máscaras|Carpeta predeterminada|Importar copia|Copia gestionada|Archivo externo|Autor|Descripción|Aplicar máscara|¿Eliminar esta copia gestionada?|Nombre en uso|Nombre no válido",
        "fr": "Fenêtre principale|Gérer les habillages|Dossier des habillages|Dossier par défaut|Importer une copie|Copie gérée|Fichier externe|Auteur|Description|Appliquer|Supprimer cette copie gérée par le lecteur ?|Nom déjà utilisé|Nom incorrect",
        "it": "Finestra principale|Gestisci skin|Cartella skin|Cartella predefinita|Importa copia|Copia gestita|File esterno|Autore|Descrizione|Usa skin|Rimuovere questa copia gestita?|Nome già in uso|Nome non valido",
        "pt": "Janela principal|Gerir skins|Pasta de skins|Pasta predefinida|Importar cópia|Cópia gerida|Ficheiro externo|Autor|Descrição|Aplicar skin|Remover esta cópia gerida pelo leitor?|Nome já utilizado|Nome inválido",
        "ru": "Главное окно|Управление обложками|Папка обложек|Папка по умолчанию|Импортировать копию|Копия в проигрывателе|Внешний файл|Автор|Описание|Применить обложку|Удалить эту копию из проигрывателя?|Имя уже используется|Недопустимое имя",
        "zh": "主窗口|管理皮肤|皮肤文件夹|默认文件夹|导入副本|受管理的副本|外部文件|作者|说明|应用皮肤|要移除此受管理的副本吗？|名称已被使用|名称无效",
        "ja": "メインウィンドウ|スキンの管理|スキンフォルダー|既定のフォルダー|コピーを取り込む|管理対象のコピー|外部ファイル|作者|説明|スキンを適用|管理対象のコピーを削除しますか？|この名前は既に使われています|無効な名前",
        "ar": "النافذة الرئيسية|إدارة المظاهر|مجلد المظاهر|المجلد الافتراضي|استيراد نسخة|نسخة يديرها المشغل|ملف خارجي|المؤلف|الوصف|تطبيق المظهر|هل تريد إزالة هذه النسخة التي يديرها المشغل؟|الاسم مستخدم بالفعل|اسم غير صالح",
        "hi": "मुख्य विंडो|स्किन प्रबंधित करें|स्किन फ़ोल्डर|डिफ़ॉल्ट फ़ोल्डर|कॉपी आयात करें|प्रबंधित कॉपी|बाहरी फ़ाइल|लेखक|विवरण|स्किन लागू करें|यह प्रबंधित कॉपी हटाएँ?|नाम पहले से उपयोग में है|अमान्य नाम",
    }
)

extend(
    {
        "en": "File associations|Choose file types…|Choose which files open in LinxAmp when you double-click them.|Only checked types will change. You can return here from Settings (Ctrl+P).|File type|Current app|Skip|Set as default|Already default|No default|Install the LinxAmp desktop launcher first.|Could not change the default app for these file types.",
        "ro": "Asocieri de fișiere|Alege tipurile de fișiere…|Alege ce fișiere se deschid în LinxAmp la dublu clic.|Se modifică doar tipurile bifate. Poți reveni aici din Setări (Ctrl+P).|Tip de fișier|Aplicație curentă|Omite|Setează ca implicită|Deja implicită|Nicio aplicație implicită|Instalează mai întâi lansatorul LinxAmp pentru desktop.|Nu s-a putut schimba aplicația implicită pentru aceste tipuri de fișiere.",
        "de": "Dateizuordnungen|Dateitypen auswählen…|Wähle, welche Dateien sich per Doppelklick in LinxAmp öffnen.|Nur markierte Dateitypen werden geändert. Über die Einstellungen (Ctrl+P) kommst du hierher zurück.|Dateityp|Aktuelle App|Überspringen|Als Standard festlegen|Bereits Standard|Kein Standard|Installiere zuerst den Desktop-Starter für LinxAmp.|Die Standard-App für diese Dateitypen konnte nicht geändert werden.",
        "es": "Asociaciones de archivos|Elegir tipos de archivo…|Elige qué archivos se abren en LinxAmp al hacer doble clic.|Solo cambiarán los tipos marcados. Puedes volver aquí desde Ajustes (Ctrl+P).|Tipo de archivo|Aplicación actual|Omitir|Usar por defecto|Ya es la predeterminada|Sin predeterminada|Instala primero el lanzador de escritorio de LinxAmp.|No se pudo cambiar la aplicación predeterminada para estos tipos de archivo.",
        "fr": "Associations de fichiers|Choisir les types de fichiers…|Choisissez les fichiers à ouvrir dans LinxAmp par double-clic.|Seuls les types cochés seront modifiés. Vous pouvez revenir ici depuis les Paramètres (Ctrl+P).|Type de fichier|Application actuelle|Ignorer|Définir par défaut|Déjà par défaut|Aucune par défaut|Installez d’abord le lanceur de bureau de LinxAmp.|Impossible de changer l’application par défaut pour ces types de fichiers.",
        "it": "Associazioni dei file|Scegli tipi di file…|Scegli quali file aprire in LinxAmp con un doppio clic.|Verranno modificati solo i tipi selezionati. Puoi tornare qui da Impostazioni (Ctrl+P).|Tipo di file|App attuale|Salta|Imposta come predefinita|Già predefinita|Nessuna predefinita|Installa prima l’avviatore desktop di LinxAmp.|Impossibile cambiare l’app predefinita per questi tipi di file.",
        "pt": "Associações de arquivos|Escolher tipos de arquivo…|Escolha quais arquivos abrir no LinxAmp com um clique duplo.|Só os tipos marcados serão alterados. Você pode voltar aqui em Configurações (Ctrl+P).|Tipo de arquivo|Aplicativo atual|Pular|Definir como padrão|Já é o padrão|Sem padrão|Instale primeiro o lançador do LinxAmp para a área de trabalho.|Não foi possível alterar o aplicativo padrão para estes tipos de arquivo.",
        "ru": "Ассоциации файлов|Выбрать типы файлов…|Выберите, какие файлы открывать в LinxAmp двойным щелчком.|Изменятся только отмеченные типы. Сюда можно вернуться через «Настройки» (Ctrl+P).|Тип файла|Текущее приложение|Пропустить|Назначить по умолчанию|Уже по умолчанию|Не задано|Сначала установите ярлык LinxAmp для рабочего стола.|Не удалось изменить приложение по умолчанию для этих типов файлов.",
        "zh": "文件关联|选择文件类型…|选择双击时用 LinxAmp 打开的文件。|仅更改勾选的类型。可从“设置”(Ctrl+P) 返回此处。|文件类型|当前应用|跳过|设为默认|已是默认应用|无默认应用|请先安装 LinxAmp 桌面启动器。|无法更改这些文件类型的默认应用。",
        "ja": "ファイルの関連付け|ファイルの種類を選択…|ダブルクリックしたときに LinxAmp で開くファイルを選んでください。|チェックした種類だけが変更されます。「設定」(Ctrl+P) からここに戻れます。|ファイルの種類|現在のアプリ|スキップ|既定に設定|既定に設定済み|未設定|先に LinxAmp のデスクトップランチャーをインストールしてください。|選択したファイル形式の既定アプリを変更できませんでした。",
        "ar": "ارتباطات الملفات|اختر أنواع الملفات…|اختر الملفات التي يفتحها LinxAmp عند النقر المزدوج عليها.|ستتغير الأنواع المحددة فقط. يمكنك العودة إلى هنا من الإعدادات (Ctrl+P).|نوع الملف|التطبيق الحالي|تخطٍّ|تعيين كافتراضي|افتراضي بالفعل|لا يوجد تطبيق افتراضي|ثبّت أولًا مشغّل LinxAmp لسطح المكتب.|تعذّر تغيير التطبيق الافتراضي لأنواع الملفات هذه.",
        "hi": "फ़ाइल संबद्धताएँ|फ़ाइल प्रकार चुनें…|चुनें कि डबल-क्लिक करने पर कौन सी फ़ाइलें LinxAmp में खुलें।|सिर्फ़ चुने गए प्रकार बदलेंगे। आप सेटिंग्स (Ctrl+P) से यहाँ वापस आ सकते हैं।|फ़ाइल प्रकार|मौजूदा ऐप|छोड़ें|डिफ़ॉल्ट बनाएँ|पहले से डिफ़ॉल्ट|कोई डिफ़ॉल्ट नहीं|पहले LinxAmp का डेस्कटॉप लॉन्चर इंस्टॉल करें।|इन फ़ाइल प्रकारों के लिए डिफ़ॉल्ट ऐप नहीं बदला जा सका।",
    }
)

extend(
    {
        "en": "Common audio",
        "ro": "Audio uzual",
        "de": "Gängige Audioformate",
        "es": "Audio habitual",
        "fr": "Formats audio courants",
        "it": "Audio comuni",
        "pt": "Áudio comum",
        "ru": "Основные аудиоформаты",
        "zh": "常用音频",
        "ja": "一般的な音声形式",
        "ar": "صيغ الصوت الشائعة",
        "hi": "सामान्य ऑडियो",
    }
)

extend(
    {
        "en": "Edit selected files|Tick a field to change it. A checked empty field removes that tag.|Mixed values|Unchanged|Embedded front cover|Choose image…|No front cover|Invalid image. Choose a JPEG or PNG up to 16 MiB and 48 megapixels.|Review changes|Back|Retry failed files|Failed|Cancelled|Status|Read-only file|Hard-linked file|Unsupported format|File not found|Could not read tags|Could not save tags|Not enough free space|Invalid tag value|Remove front cover|Remove tag|Add front cover|Replace front cover|No changes|Already saving tags|Changes",
        "ro": "Editează fișierele selectate|Bifează câmpurile pe care vrei să le modifici. Dacă lași un câmp bifat necompletat, eticheta respectivă se șterge.|Valori diferite|Fără modificări|Copertă frontală încorporată|Alege o imagine…|Fără copertă frontală|Imagine nevalidă. Alege un fișier JPEG sau PNG de cel mult 16 MiB și 48 de megapixeli.|Verifică modificările|Înapoi|Reîncearcă salvarea fișierelor cu erori|Eșec|Anulat|Stare|Fișier doar pentru citire|Fișier cu mai multe legături fizice|Format neacceptat|Fișierul nu a fost găsit|Etichetele nu au putut fi citite|Etichetele nu au putut fi salvate|Spațiu liber insuficient|Valoare nevalidă pentru etichetă|Elimină coperta frontală|Elimină eticheta|Adaugă o copertă frontală|Înlocuiește coperta frontală|Nicio modificare|Salvarea etichetelor este deja în curs|Modificări",
        "de": "Ausgewählte Dateien bearbeiten|Markiere die Felder, die du ändern möchtest. Bleibt ein markiertes Feld leer, wird das zugehörige Tag entfernt.|Unterschiedliche Werte|Unverändert|Eingebettetes Frontcover|Bild auswählen…|Kein Frontcover|Ungültiges Bild. Wähle eine JPEG- oder PNG-Datei mit höchstens 16 MiB und 48 Megapixeln.|Änderungen prüfen|Zurück|Dateien mit Fehlern erneut speichern|Fehlgeschlagen|Abgebrochen|Status|Schreibgeschützte Datei|Datei mit mehreren Hardlinks|Nicht unterstütztes Format|Datei nicht gefunden|Tags konnten nicht gelesen werden|Tags konnten nicht gespeichert werden|Nicht genügend Speicherplatz|Ungültiger Tag-Wert|Frontcover entfernen|Tag entfernen|Frontcover hinzufügen|Frontcover ersetzen|Keine Änderungen|Tags werden bereits gespeichert|Änderungen",
        "es": "Editar archivos seleccionados|Marca los campos que quieras cambiar. Si dejas vacío un campo marcado, se eliminará la etiqueta correspondiente.|Valores distintos|Sin modificar|Portada incrustada|Elegir imagen…|Sin portada|Imagen no válida. Elige un archivo JPEG o PNG de hasta 16 MiB y 48 megapíxeles.|Revisar cambios|Atrás|Reintentar archivos con errores|Error|Cancelado|Estado|Archivo de solo lectura|Archivo con varios enlaces físicos|Formato no compatible|Archivo no encontrado|No se pudieron leer las etiquetas|No se pudieron guardar las etiquetas|Espacio libre insuficiente|Valor de etiqueta no válido|Quitar portada|Quitar etiqueta|Añadir portada|Reemplazar portada|Sin cambios|Ya se están guardando las etiquetas|Cambios",
        "fr": "Modifier les fichiers sélectionnés|Cochez les champs à modifier. Si vous laissez un champ coché vide, le tag correspondant sera supprimé.|Valeurs différentes|Inchangé|Pochette avant intégrée|Choisir une image…|Aucune pochette avant|Image non valide. Choisissez un fichier JPEG ou PNG de 16 Mio et 48 mégapixels maximum.|Vérifier les modifications|Retour|Réessayer pour les fichiers en échec|Échec|Annulé|État|Fichier en lecture seule|Fichier avec plusieurs liens physiques|Format non pris en charge|Fichier introuvable|Impossible de lire les tags|Impossible d’enregistrer les tags|Espace libre insuffisant|Valeur de tag non valide|Retirer la pochette avant|Supprimer le tag|Ajouter une pochette avant|Remplacer la pochette avant|Aucune modification|Enregistrement des tags déjà en cours|Modifications",
        "it": "Modifica i file selezionati|Spunta i campi da modificare. Se lasci vuoto un campo spuntato, il tag corrispondente verrà rimosso.|Valori diversi|Invariato|Copertina anteriore incorporata|Scegli un’immagine…|Nessuna copertina anteriore|Immagine non valida. Scegli un file JPEG o PNG di massimo 16 MiB e 48 megapixel.|Verifica modifiche|Indietro|Riprova con i file in errore|Errore|Annullato|Stato|File di sola lettura|File con più collegamenti fisici|Formato non supportato|File non trovato|Impossibile leggere i tag|Impossibile salvare i tag|Spazio libero insufficiente|Valore del tag non valido|Rimuovi copertina anteriore|Rimuovi tag|Aggiungi copertina anteriore|Sostituisci copertina anteriore|Nessuna modifica|Salvataggio dei tag già in corso|Modifiche",
        "pt": "Editar arquivos selecionados|Marque os campos que deseja alterar. Se deixar um campo marcado em branco, a etiqueta correspondente será removida.|Valores diferentes|Sem alteração|Capa frontal incorporada|Escolher imagem…|Sem capa frontal|Imagem inválida. Escolha um arquivo JPEG ou PNG com até 16 MiB e 48 megapixels.|Revisar alterações|Voltar|Tentar novamente os arquivos com erro|Falha|Cancelado|Status|Arquivo somente leitura|Arquivo com vários links físicos|Formato incompatível|Arquivo não encontrado|Não foi possível ler as etiquetas|Não foi possível salvar as etiquetas|Espaço livre insuficiente|Valor de etiqueta inválido|Remover capa frontal|Remover etiqueta|Adicionar capa frontal|Substituir capa frontal|Nenhuma alteração|As etiquetas já estão sendo salvas|Alterações",
        "ru": "Изменить выбранные файлы|Отметьте поля, которые хотите изменить. Если оставить отмеченное поле пустым, соответствующий тег будет удалён.|Разные значения|Без изменений|Встроенная обложка альбома|Выбрать изображение…|Нет обложки альбома|Недопустимое изображение. Выберите файл JPEG или PNG размером до 16 МиБ и разрешением до 48 мегапикселей.|Проверить изменения|Назад|Повторить для файлов с ошибками|Ошибка|Отменено|Статус|Файл только для чтения|Файл с несколькими жёсткими ссылками|Формат не поддерживается|Файл не найден|Не удалось прочитать теги|Не удалось сохранить теги|Недостаточно свободного места|Недопустимое значение тега|Удалить обложку альбома|Удалить тег|Добавить обложку альбома|Заменить обложку альбома|Нет изменений|Теги уже сохраняются|Изменения",
        "zh": "编辑所选文件|勾选要修改的字段。如果勾选后将字段留空，系统将删除相应的标签。|值不一致|保持不变|内嵌封面|选择图片…|无封面|图片无效。请选择大小不超过 16 MiB、像素不超过 4800 万的 JPEG 或 PNG 图片。|检查更改|返回|重试失败的文件|失败|已取消|状态|只读文件|文件有多个硬链接|不支持的格式|找不到文件|无法读取标签|无法保存标签|可用空间不足|标签值无效|移除封面|移除标签|添加封面|替换封面|无更改|正在保存标签|更改",
        "ja": "選択したファイルを編集|変更する項目にチェックを入れてください。チェックした項目を空欄にすると、対応するタグが削除されます。|値が異なります|変更しない|埋め込みのフロントカバー|画像を選択…|フロントカバーなし|画像が無効です。16 MiB 以下、4,800 万画素以下の JPEG または PNG 画像を選択してください。|変更内容を確認|戻る|失敗したファイルを再試行|失敗|キャンセル済み|状態|読み取り専用ファイル|複数のハードリンクがあるファイル|未対応の形式|ファイルが見つかりません|タグを読み取れませんでした|タグを保存できませんでした|空き容量が不足しています|タグの値が無効です|フロントカバーを削除|タグを削除|フロントカバーを追加|フロントカバーを置換|変更なし|すでにタグを保存中です|変更内容",
        "ar": "تعديل الملفات المحددة|حدّد الحقول التي تريد تعديلها. إذا تركت حقلًا محددًا فارغًا، فسيُحذف الوسم المقابل له.|قيم مختلفة|دون تغيير|الغلاف الأمامي المضمّن|اختر صورة…|لا يوجد غلاف أمامي|الصورة غير صالحة. اختر صورة JPEG أو PNG لا يتجاوز حجمها 16 MiB ودقتها 48 ميغابكسل.|مراجعة التغييرات|رجوع|إعادة محاولة حفظ الملفات التي فشلت|فشل|أُلغي|الحالة|ملف للقراءة فقط|ملف له عدة روابط صلبة|تنسيق غير مدعوم|الملف غير موجود|تعذّرت قراءة الوسوم|تعذّر حفظ الوسوم|المساحة المتاحة غير كافية|قيمة الوسم غير صالحة|إزالة الغلاف الأمامي|إزالة الوسم|إضافة غلاف أمامي|استبدال الغلاف الأمامي|لا توجد تغييرات|جارٍ حفظ الوسوم بالفعل|التغييرات",
        "hi": "चुनी गई फ़ाइलें संपादित करें|जिन फ़ील्ड को बदलना है, उन पर सही का निशान लगाएँ। चुनी हुई फ़ील्ड खाली छोड़ने पर उसका टैग हट जाएगा।|अलग-अलग मान|कोई बदलाव नहीं|फ़ाइल में शामिल सामने का कवर|चित्र चुनें…|सामने का कवर नहीं है|चित्र अमान्य है। अधिकतम 16 MiB और 48 मेगापिक्सेल का JPEG या PNG चित्र चुनें।|बदलाव जाँचें|वापस|असफल फ़ाइलों के लिए फिर से कोशिश करें|असफल|रद्द किया गया|स्थिति|केवल पढ़ने योग्य फ़ाइल|फ़ाइल के कई हार्ड लिंक हैं|यह फ़ॉर्मैट समर्थित नहीं है|फ़ाइल नहीं मिली|टैग पढ़े नहीं जा सके|टैग सहेजे नहीं जा सके|खाली जगह पर्याप्त नहीं है|टैग का मान अमान्य है|सामने का कवर हटाएँ|टैग हटाएँ|सामने का कवर जोड़ें|सामने का कवर बदलें|कोई बदलाव नहीं हुआ|टैग पहले से सहेजे जा रहे हैं|बदलाव",
    }
)

extend(
    {
        "en": "Convert selection…|Preview|Converted|Destination|Filename pattern|Sample rate|Channels|Compression level|Bit depth|Mono|Stereo|Default|Existing files are skipped. Recheck ReplayGain after conversion.",
        "ro": "Convertește selecția…|Previzualizare|Convertite|Destinație|Model de nume|Frecvență de eșantionare|Canale|Nivel de compresie|Adâncime de biți|Mono|Stereo|Implicit|Fișierele existente sunt omise. Reanalizează ReplayGain după conversie.",
        "de": "Auswahl konvertieren…|Vorschau|Konvertiert|Ziel|Dateinamensmuster|Abtastrate|Kanäle|Kompressionsstufe|Bittiefe|Mono|Stereo|Standard|Vorhandene Dateien werden übersprungen. ReplayGain nach der Konvertierung neu analysieren.",
        "es": "Convertir selección…|Vista previa|Convertidos|Destino|Patrón de nombre|Frecuencia de muestreo|Canales|Nivel de compresión|Profundidad de bits|Mono|Estéreo|Predeterminado|Se omiten los archivos existentes. Vuelve a analizar ReplayGain tras la conversión.",
        "fr": "Convertir la sélection…|Aperçu|Convertis|Destination|Modèle de nom|Fréquence d’échantillonnage|Canaux|Niveau de compression|Profondeur en bits|Mono|Stéréo|Par défaut|Les fichiers existants sont ignorés. Relancez l’analyse ReplayGain après la conversion.",
        "it": "Converti selezione…|Anteprima|Convertiti|Destinazione|Modello del nome|Frequenza di campionamento|Canali|Livello di compressione|Profondità in bit|Mono|Stereo|Predefinito|I file esistenti vengono ignorati. Ripeti l’analisi ReplayGain dopo la conversione.",
        "pt": "Converter seleção…|Pré-visualização|Convertidos|Destino|Padrão de nome|Taxa de amostragem|Canais|Nível de compressão|Profundidade de bits|Mono|Estéreo|Padrão|Os arquivos existentes serão ignorados. Repita a análise ReplayGain após a conversão.",
        "ru": "Преобразовать выбранное…|Предпросмотр|Преобразовано|Папка назначения|Шаблон имени|Частота дискретизации|Каналы|Степень сжатия|Разрядность|Моно|Стерео|По умолчанию|Существующие файлы пропускаются. После преобразования повторите анализ ReplayGain.",
        "zh": "转换所选文件…|预览|已转换|目标文件夹|文件名模板|采样率|声道|压缩级别|位深|单声道|立体声|默认|跳过已有文件。转换后请重新分析 ReplayGain。",
        "ja": "選択項目を変換…|プレビュー|変換済み|保存先|ファイル名の書式|サンプルレート|チャンネル|圧縮レベル|ビット深度|モノラル|ステレオ|既定|既存のファイルはスキップします。変換後に ReplayGain を再解析してください。",
        "ar": "تحويل المحدد…|معاينة|تم التحويل|الوجهة|نمط اسم الملف|معدل أخذ العينات|القنوات|مستوى الضغط|عمق البت|أحادي|ستريو|افتراضي|يتم تخطي الملفات الموجودة. أعد تحليل ReplayGain بعد التحويل.",
        "hi": "चुनी हुई फ़ाइलें बदलें…|पूर्वावलोकन|बदली गईं|गंतव्य|फ़ाइल नाम का प्रारूप|सैंपल दर|चैनल|संपीड़न स्तर|बिट गहराई|मोनो|स्टीरियो|डिफ़ॉल्ट|मौजूदा फ़ाइलें छोड़ दी जाएँगी। रूपांतरण के बाद ReplayGain का फिर से विश्लेषण करें।",
    }
)

extend(
    {
        "en": "Invalid conversion profile|Invalid filename pattern|Invalid destination folder|File already exists|Duplicate destination|FFmpeg not found|Conversion failed|ReplayGain removed|Some tags were not preserved|Front cover not preserved",
        "ro": "Profil de conversie nevalid|Model de nume nevalid|Dosar de destinație nevalid|Fișierul există deja|Destinație duplicată|FFmpeg nu a fost găsit|Conversia a eșuat|ReplayGain eliminat|Unele etichete nu au fost păstrate|Coperta nu a fost păstrată",
        "de": "Ungültiges Konvertierungsprofil|Ungültiges Dateinamensmuster|Ungültiger Zielordner|Datei existiert bereits|Doppeltes Ziel|FFmpeg nicht gefunden|Konvertierung fehlgeschlagen|ReplayGain entfernt|Einige Tags wurden nicht übernommen|Cover wurde nicht übernommen",
        "es": "Perfil de conversión no válido|Patrón de nombre no válido|Carpeta de destino no válida|El archivo ya existe|Destino duplicado|No se encontró FFmpeg|Error de conversión|ReplayGain eliminado|No se conservaron algunas etiquetas|No se conservó la portada",
        "fr": "Profil de conversion invalide|Modèle de nom invalide|Dossier de destination invalide|Le fichier existe déjà|Destination en double|FFmpeg introuvable|Échec de la conversion|ReplayGain supprimé|Certains tags n’ont pas été conservés|Pochette non conservée",
        "it": "Profilo di conversione non valido|Modello del nome non valido|Cartella di destinazione non valida|Il file esiste già|Destinazione duplicata|FFmpeg non trovato|Conversione non riuscita|ReplayGain rimosso|Alcuni tag non sono stati mantenuti|Copertina non mantenuta",
        "pt": "Perfil de conversão inválido|Padrão de nome inválido|Pasta de destino inválida|O arquivo já existe|Destino duplicado|FFmpeg não encontrado|Falha na conversão|ReplayGain removido|Algumas etiquetas não foram preservadas|Capa não preservada",
        "ru": "Неверный профиль преобразования|Неверный шаблон имени|Неверная папка назначения|Файл уже существует|Повторяющийся путь|FFmpeg не найден|Ошибка преобразования|ReplayGain удалён|Некоторые теги не сохранены|Обложка не сохранена",
        "zh": "转换配置无效|文件名模板无效|目标文件夹无效|文件已存在|目标重复|找不到 FFmpeg|转换失败|已移除 ReplayGain|部分标签未保留|未保留封面",
        "ja": "変換設定が無効です|ファイル名の書式が無効です|保存先が無効です|ファイルが既に存在します|保存先が重複しています|FFmpeg が見つかりません|変換に失敗しました|ReplayGain を削除しました|一部のタグを保持できませんでした|表紙を保持できませんでした",
        "ar": "ملف تحويل غير صالح|نمط اسم الملف غير صالح|مجلد الوجهة غير صالح|الملف موجود بالفعل|وجهة مكررة|لم يتم العثور على FFmpeg|فشل التحويل|تمت إزالة ReplayGain|لم يتم الاحتفاظ ببعض الوسوم|لم يتم الاحتفاظ بالغلاف",
        "hi": "अमान्य रूपांतरण प्रोफ़ाइल|फ़ाइल नाम का प्रारूप अमान्य है|गंतव्य फ़ोल्डर अमान्य है|फ़ाइल पहले से मौजूद है|गंतव्य दोहराया गया|FFmpeg नहीं मिला|रूपांतरण विफल|ReplayGain हटाया गया|कुछ टैग सुरक्षित नहीं रखे जा सके|मुखपृष्ठ सुरक्षित नहीं रखा जा सका",
    }
)

extend(
    {
        "en": "Audio output|System default|No other outputs available|Audio output unavailable. Using the system default.",
        "ro": "Ieșire audio|Ieșirea implicită a sistemului|Nu sunt disponibile alte ieșiri|Ieșirea audio nu este disponibilă. Se folosește ieșirea implicită a sistemului.",
        "de": "Audioausgabe|Systemstandard|Keine weiteren Ausgänge verfügbar|Audioausgang nicht verfügbar. Der Systemstandard wird verwendet.",
        "es": "Salida de audio|Predeterminada del sistema|No hay otras salidas disponibles|La salida de audio no está disponible. Se usará la predeterminada del sistema.",
        "fr": "Sortie audio|Sortie par défaut du système|Aucune autre sortie disponible|Sortie audio indisponible. La sortie par défaut du système est utilisée.",
        "it": "Uscita audio|Predefinita di sistema|Nessun’altra uscita disponibile|Uscita audio non disponibile. Verrà usata quella predefinita di sistema.",
        "pt": "Saída de áudio|Padrão do sistema|Nenhuma outra saída disponível|Saída de áudio indisponível. Será usada a saída padrão do sistema.",
        "ru": "Аудиовыход|По умолчанию в системе|Других доступных выходов нет|Аудиовыход недоступен. Используется системный выход по умолчанию.",
        "zh": "音频输出|系统默认|没有其他可用的输出设备|音频输出不可用。已切换到系统默认输出。",
        "ja": "音声出力|システムの既定値|ほかに使用できる出力はありません|音声出力を使用できません。システム既定の出力に切り替えました。",
        "ar": "مخرج الصوت|الإعداد الافتراضي للنظام|لا توجد مخارج أخرى متاحة|مخرج الصوت غير متاح. يُستخدم الآن مخرج الصوت الافتراضي للنظام.",
        "hi": "ऑडियो आउटपुट|सिस्टम का डिफ़ॉल्ट|कोई अन्य आउटपुट उपलब्ध नहीं है|ऑडियो आउटपुट उपलब्ध नहीं है। सिस्टम का डिफ़ॉल्ट आउटपुट इस्तेमाल किया जा रहा है।",
    }
)

extend(
    {
        "en": "Scan ReplayGain|Track gain|Track peak|Album gain|Album peak|Save checked files|Check album|Uncheck album|No measurable audio|Analysis failed|Album incomplete|FFmpeg is required|Select the files to update. No audio is changed.|Opus stores R128 gains only.",
        "ro": "Analiză ReplayGain|Câștig piesă|Vârf piesă|Câștig album|Vârf album|Salvează fișierele bifate|Bifează albumul|Debifează albumul|Nu există sunet măsurabil|Analiza a eșuat|Album incomplet|Este necesar FFmpeg|Selectează fișierele de actualizat. Sunetul rămâne neschimbat.|Pentru Opus se salvează doar câștigurile R128.",
        "de": "ReplayGain analysieren|Titelverstärkung|Titelspitze|Albumverstärkung|Albumspitze|Markierte Dateien speichern|Album markieren|Markierung aufheben|Kein messbares Audiosignal|Analyse fehlgeschlagen|Album unvollständig|FFmpeg wird benötigt|Wähle die zu aktualisierenden Dateien aus. Die Audiodaten bleiben unverändert.|Bei Opus werden nur R128-Verstärkungswerte gespeichert.",
        "es": "Analizar ReplayGain|Ganancia de pista|Pico de pista|Ganancia de álbum|Pico de álbum|Guardar archivos marcados|Marcar álbum|Desmarcar álbum|No hay audio medible|Error de análisis|Álbum incompleto|Se requiere FFmpeg|Selecciona los archivos que se actualizarán. El audio no se modificará.|En Opus solo se guardan las ganancias R128.",
        "fr": "Analyser ReplayGain|Gain du titre|Crête du titre|Gain de l’album|Crête de l’album|Enregistrer les fichiers cochés|Cocher l’album|Décocher l’album|Aucun signal audio mesurable|Échec de l’analyse|Album incomplet|FFmpeg est requis|Sélectionnez les fichiers à mettre à jour. Le son reste inchangé.|Pour Opus, seuls les gains R128 sont enregistrés.",
        "it": "Analizza ReplayGain|Guadagno traccia|Picco traccia|Guadagno album|Picco album|Salva file selezionati|Seleziona album|Deseleziona album|Nessun segnale audio misurabile|Analisi non riuscita|Album incompleto|È necessario FFmpeg|Seleziona i file da aggiornare. L’audio rimane invariato.|Per Opus si salvano solo i guadagni R128.",
        "pt": "Analisar ReplayGain|Ganho da faixa|Pico da faixa|Ganho do álbum|Pico do álbum|Salvar arquivos marcados|Marcar álbum|Desmarcar álbum|Nenhum áudio mensurável|Falha na análise|Álbum incompleto|É necessário o FFmpeg|Selecione os arquivos a atualizar. O áudio não será alterado.|Para Opus, apenas os ganhos R128 são salvos.",
        "ru": "Анализ ReplayGain|Усиление трека|Пик трека|Усиление альбома|Пик альбома|Сохранить отмеченные файлы|Отметить альбом|Снять отметки с альбома|Нет сигнала для измерения|Ошибка анализа|Неполный альбом|Требуется FFmpeg|Выберите файлы для обновления. Звук не изменится.|Для Opus сохраняются только значения усиления R128.",
        "zh": "扫描 ReplayGain|曲目增益|曲目峰值|专辑增益|专辑峰值|保存勾选的文件|勾选专辑|取消勾选专辑|无可测量的音频|分析失败|专辑不完整|需要 FFmpeg|选择要更新的文件。音频内容保持不变。|Opus 仅保存 R128 增益。",
        "ja": "ReplayGain を解析|曲のゲイン|曲のピーク|アルバムのゲイン|アルバムのピーク|チェックしたファイルを保存|アルバムを選択|アルバムの選択を解除|測定可能な音声がありません|解析に失敗しました|アルバムが不完全です|FFmpeg が必要です|更新するファイルを選択してください。音声は変更されません。|Opus では R128 ゲインのみ保存します。",
        "ar": "تحليل ReplayGain|كسب المقطع|ذروة المقطع|كسب الألبوم|ذروة الألبوم|حفظ الملفات المحددة|تحديد الألبوم|إلغاء تحديد الألبوم|لا توجد إشارة صوتية قابلة للقياس|فشل التحليل|الألبوم غير مكتمل|يلزم تثبيت FFmpeg|حدد الملفات المراد تحديثها. سيبقى الصوت دون تغيير.|تُحفظ قيم كسب R128 فقط لملفات Opus.",
        "hi": "ReplayGain का विश्लेषण करें|ट्रैक गेन|ट्रैक पीक|एल्बम गेन|एल्बम पीक|चुनी गई फ़ाइलें सहेजें|एल्बम चुनें|एल्बम का चयन हटाएँ|मापने योग्य ऑडियो नहीं है|विश्लेषण विफल रहा|एल्बम अधूरा है|FFmpeg आवश्यक है|अपडेट करने के लिए फ़ाइलें चुनें। ऑडियो नहीं बदलेगा।|Opus में केवल R128 गेन सहेजे जाते हैं।",
    }
)

extend(
    {
        "en": "Saved requests|Request first|Request last|Play requests now|Manage requests|Request results|Load|Save as…|Delete|Delete saved requests?|Replace saved requests?|Load on startup|Favorite|Import playlist folder|Scanning playlists|No readable playlists found",
        "ro": "Cereri salvate|Cerere la început|Cerere la final|Redă acum cererile|Gestionează cererile|Solicită piesele găsite|Încarcă|Salvează ca…|Șterge|Ștergi cererile salvate?|Înlocuiești cererile salvate?|Încarcă la pornire|Favorită|Importă dosarul cu liste de redare|Se scanează listele de redare|Nu s-au găsit liste de redare care pot fi citite",
        "de": "Gespeicherte Musikwünsche|Wunsch an den Anfang|Wunsch ans Ende|Wünsche jetzt abspielen|Musikwünsche verwalten|Gefundene Titel wünschen|Laden|Speichern unter…|Löschen|Gespeicherte Wünsche löschen?|Gespeicherte Wünsche ersetzen?|Beim Start laden|Favorit|Wiedergabelistenordner importieren|Wiedergabelisten werden eingelesen|Keine lesbaren Wiedergabelisten gefunden",
        "es": "Peticiones guardadas|Pedir al principio|Pedir al final|Reproducir peticiones ahora|Gestionar peticiones|Pedir resultados|Cargar|Guardar como…|Eliminar|¿Eliminar las peticiones guardadas?|¿Reemplazar las peticiones guardadas?|Cargar al iniciar|Favorita|Importar carpeta de listas|Explorando listas|No se encontraron listas legibles",
        "fr": "Demandes enregistrées|En tête des demandes|À la fin des demandes|Lire les demandes maintenant|Gérer les demandes|Demander les titres trouvés|Charger|Enregistrer sous…|Supprimer|Supprimer les demandes enregistrées ?|Remplacer les demandes enregistrées ?|Charger au démarrage|Favori|Importer un dossier de listes|Analyse des listes|Aucune liste lisible trouvée",
        "it": "Richieste salvate|In cima alle richieste|In fondo alle richieste|Riproduci ora le richieste|Gestisci richieste|Richiedi i brani trovati|Carica|Salva con nome…|Elimina|Eliminare le richieste salvate?|Sostituire le richieste salvate?|Carica all’avvio|Preferita|Importa cartella di playlist|Scansione delle playlist|Nessuna playlist leggibile trovata",
        "pt": "Pedidos salvos|No início dos pedidos|No fim dos pedidos|Reproduzir pedidos agora|Gerenciar pedidos|Pedir faixas encontradas|Carregar|Salvar como…|Excluir|Excluir os pedidos salvos?|Substituir os pedidos salvos?|Carregar ao iniciar|Favorita|Importar pasta de listas|Verificando listas|Nenhuma lista legível encontrada",
        "ru": "Сохранённые заявки|В начало заявок|В конец заявок|Воспроизвести заявки сейчас|Управление заявками|Заказать найденные треки|Загрузить|Сохранить как…|Удалить|Удалить сохранённые заявки?|Заменить сохранённые заявки?|Загружать при запуске|Избранное|Импорт папки с плейлистами|Сканирование плейлистов|Нет доступных для чтения плейлистов",
        "zh": "已保存的点播列表|插入点播列表开头|添加到点播列表末尾|立即播放点播列表|管理点播|点播搜索结果|加载|另存为…|删除|删除已保存的点播列表？|替换已保存的点播列表？|启动时加载|收藏|导入播放列表文件夹|正在扫描播放列表|未找到可读取的播放列表",
        "ja": "保存済みのリクエスト|リクエストの先頭に追加|リクエストの末尾に追加|リクエストを今すぐ再生|リクエストを管理|検索結果をリクエスト|読み込む|名前を付けて保存…|削除|保存済みのリクエストを削除しますか？|保存済みのリクエストを置き換えますか？|起動時に読み込む|お気に入り|プレイリストのフォルダーを取り込む|プレイリストをスキャン中|読み込めるプレイリストがありません",
        "ar": "الطلبات المحفوظة|إضافة إلى بداية الطلبات|إضافة إلى نهاية الطلبات|تشغيل الطلبات الآن|إدارة الطلبات|طلب المقاطع المطابقة|تحميل|حفظ باسم…|حذف|حذف الطلبات المحفوظة؟|استبدال الطلبات المحفوظة؟|تحميل عند بدء التشغيل|المفضلة|استيراد مجلد قوائم التشغيل|جارٍ فحص قوائم التشغيل|لم يتم العثور على قوائم تشغيل قابلة للقراءة",
        "hi": "सहेजी गई फ़रमाइशें|फ़रमाइशों में पहले जोड़ें|फ़रमाइशों में अंत में जोड़ें|फ़रमाइशें अभी चलाएँ|फ़रमाइशें प्रबंधित करें|मिले हुए ट्रैक की फ़रमाइश करें|लोड करें|इस नाम से सहेजें…|हटाएँ|सहेजी गई फ़रमाइशें हटाएँ?|सहेजी गई फ़रमाइशें बदलें?|शुरू होने पर लोड करें|पसंदीदा|प्लेलिस्ट फ़ोल्डर आयात करें|प्लेलिस्ट स्कैन हो रही हैं|पढ़ने योग्य प्लेलिस्ट नहीं मिली",
    }
)

extend(
    {
        "en": "Check for updates at startup|Check for updates at startup?|LinxAmp will contact GitHub for stable releases. You decide what to install.|Enable checks|No thanks|Install this release from GitHub? The new version starts next time.|Open the release page on GitHub? Use your package manager to install it.|Install|Open release page|Later|Installing update…|Update failed.|Update installed. Reopen LinxAmp to use it.|Could not open the release page.",
        "ro": "Verifică actualizările la pornire|Verificăm actualizările la pornire?|LinxAmp va căuta versiuni stabile pe GitHub. Tu alegi ce instalezi.|Activează verificarea|Nu, mulțumesc|Instalezi această versiune de pe GitHub? Va fi folosită la următoarea pornire.|Deschizi pagina versiunii pe GitHub? Pentru instalare folosește managerul de pachete.|Instalează|Deschide pagina versiunii|Mai târziu|Se instalează actualizarea…|Actualizarea a eșuat.|Actualizare instalată. Redeschide LinxAmp pentru a o folosi.|Nu s-a putut deschide pagina versiunii.",
        "de": "Beim Start nach Updates suchen|Beim Start nach Updates suchen?|LinxAmp sucht auf GitHub nach stabilen Versionen. Du entscheidest, was installiert wird.|Suche aktivieren|Nein, danke|Diese Version von GitHub installieren? Sie wird beim nächsten Start verwendet.|Versionsseite auf GitHub öffnen? Verwende zur Installation die Paketverwaltung.|Installieren|Versionsseite öffnen|Später|Update wird installiert…|Update fehlgeschlagen.|Update installiert. Starte LinxAmp neu, um die neue Version zu nutzen.|Die Versionsseite konnte nicht geöffnet werden.",
        "es": "Buscar actualizaciones al iniciar|¿Buscar actualizaciones al iniciar?|LinxAmp buscará versiones estables en GitHub. Tú decides qué instalar.|Activar búsqueda|No, gracias|¿Instalar esta versión desde GitHub? Se usará la próxima vez que abras LinxAmp.|¿Abrir la página de la versión en GitHub? Usa tu gestor de paquetes para instalarla.|Instalar|Abrir página de la versión|Más tarde|Instalando la actualización…|No se pudo actualizar LinxAmp.|Actualización instalada. Vuelve a abrir LinxAmp para usarla.|No se pudo abrir la página de la versión.",
        "fr": "Rechercher les mises à jour au démarrage|Rechercher les mises à jour au démarrage ?|LinxAmp recherchera les versions stables sur GitHub. Vous choisissez celles à installer.|Activer la recherche|Non merci|Installer cette version depuis GitHub ? Elle sera utilisée au prochain démarrage.|Ouvrir la page de cette version sur GitHub ? Utilisez votre gestionnaire de paquets pour l’installer.|Installer|Voir la version|Plus tard|Installation de la mise à jour…|Échec de la mise à jour.|Mise à jour installée. Relancez LinxAmp pour en profiter.|Impossible d’ouvrir la page de cette version.",
        "it": "Cerca aggiornamenti all’avvio|Cercare aggiornamenti all’avvio?|LinxAmp cercherà versioni stabili su GitHub. Decidi tu cosa installare.|Attiva la ricerca|No, grazie|Installare questa versione da GitHub? Verrà usata al prossimo avvio.|Aprire la pagina della versione su GitHub? Usa il gestore di pacchetti per installarla.|Installa|Apri pagina della versione|Più tardi|Installazione dell’aggiornamento…|Aggiornamento non riuscito.|Aggiornamento installato. Riapri LinxAmp per usare la nuova versione.|Impossibile aprire la pagina della versione.",
        "pt": "Verificar atualizações ao iniciar|Verificar atualizações ao iniciar?|O LinxAmp buscará versões estáveis no GitHub. Você decide o que instalar.|Ativar verificação|Não, obrigado|Instalar esta versão do GitHub? Ela será usada na próxima vez que você abrir o LinxAmp.|Abrir a página da versão no GitHub? Use o gerenciador de pacotes para instalar a atualização.|Instalar|Abrir página da versão|Mais tarde|Instalando atualização…|Falha na atualização.|Atualização instalada. Reabra o LinxAmp para usar a nova versão.|Não foi possível abrir a página da versão.",
        "ru": "Проверять обновления при запуске|Проверять обновления при запуске?|LinxAmp будет искать стабильные версии на GitHub. Вы решаете, что устанавливать.|Включить проверку|Нет, спасибо|Установить эту версию с GitHub? Она будет использоваться при следующем запуске.|Открыть страницу выпуска на GitHub? Для установки используйте менеджер пакетов.|Установить|Открыть страницу выпуска|Позже|Установка обновления…|Не удалось установить обновление.|Обновление установлено. Перезапустите LinxAmp, чтобы использовать новую версию.|Не удалось открыть страницу выпуска.",
        "zh": "启动时检查更新|启动时检查更新吗？|LinxAmp 将在 GitHub 上检查稳定版本。是否安装由你决定。|启用检查|不用了|要从 GitHub 安装此版本吗？下次启动时将使用新版本。|要在 GitHub 上打开此版本的发布页吗？请使用软件包管理器安装。|安装|打开发布页|稍后|正在安装更新…|更新失败。|更新已安装。请重新打开 LinxAmp 以使用新版本。|无法打开发布页。",
        "ja": "起動時に更新を確認する|起動時に更新を確認しますか？|LinxAmp は GitHub で安定版を確認します。インストールするかどうかはご自身で選べます。|確認を有効にする|いいえ|GitHub からこのバージョンをインストールしますか？次回の起動時から新しいバージョンが使われます。|GitHub のリリースページを開きますか？インストールにはパッケージマネージャーを使ってください。|インストール|リリースページを開く|後で|更新をインストールしています…|更新に失敗しました。|更新をインストールしました。LinxAmp を再起動すると新しいバージョンを使えます。|リリースページを開けませんでした。",
        "ar": "التحقق من التحديثات عند بدء التشغيل|هل تريد التحقق من التحديثات عند بدء التشغيل؟|سيبحث LinxAmp عن الإصدارات المستقرة على GitHub. أنت من يقرر ما يتم تثبيته.|تفعيل التحقق|لا، شكرًا|هل تريد تثبيت هذا الإصدار من GitHub؟ سيُستخدم الإصدار الجديد عند التشغيل التالي.|هل تريد فتح صفحة الإصدار على GitHub؟ استخدم مدير الحزم لتثبيته.|تثبيت|فتح صفحة الإصدار|لاحقًا|جارٍ تثبيت التحديث…|تعذّر تثبيت التحديث.|تم تثبيت التحديث. أعد فتح LinxAmp لاستخدام الإصدار الجديد.|تعذّر فتح صفحة الإصدار.",
        "hi": "शुरू करते समय अपडेट जाँचें|शुरू करते समय अपडेट जाँचें?|LinxAmp, GitHub पर स्थिर संस्करणों की जाँच करेगा। आप तय करेंगे कि क्या इंस्टॉल करना है।|जाँच चालू करें|नहीं, धन्यवाद|क्या GitHub से यह संस्करण इंस्टॉल करें? अगली बार LinxAmp खोलने पर नया संस्करण चलेगा।|क्या GitHub पर रिलीज़ पेज खोलें? इसे इंस्टॉल करने के लिए अपने पैकेज मैनेजर का इस्तेमाल करें।|इंस्टॉल करें|रिलीज़ पेज खोलें|बाद में|अपडेट इंस्टॉल हो रहा है…|अपडेट इंस्टॉल नहीं हो सका।|अपडेट इंस्टॉल हो गया है। नया संस्करण इस्तेमाल करने के लिए LinxAmp फिर से खोलें।|रिलीज़ पेज नहीं खुल सका।",
    }
)

# New English strings remain usable in locales awaiting a translation.
EXTRA_RO = {
    **LIBRARY_RO,
    **PODCAST_RO,
    "Static Modern skin": "Skin Modern static",
    "This skin requires scripts or unsupported features.": "Acest skin necesită scripturi sau funcții neacceptate.",
    "Global shortcuts": "Scurtături globale",
    "Enable custom shortcuts": "Activează scurtăturile personalizate",
    "Keyboard": "Tastatură",
    "Register media keys": "Înregistrează tastele multimedia",
    "Use Ctrl, Alt, Meta or a function key. Backspace clears a shortcut.": "Folosește Ctrl, Alt, Meta sau o tastă funcțională. Backspace șterge scurtătura.",
    "Shortcut unavailable": "Scurtătură indisponibilă",
    "Desktop shortcut permission unavailable or declined": "Permisiunea pentru scurtături globale este indisponibilă sau a fost refuzată",
    "Some shortcuts were not assigned by the desktop": "Unele scurtături nu au fost atribuite de sistem",
    "Show video on the first frame": "Afișează fereastra video de la primul cadru",
    "Keep the video window open after playback": "Păstrează fereastra video după redare",
    "Stop playback when closing video": "Oprește redarea la închiderea ferestrei video",
    "Keep the screen awake during video": "Menține ecranul activ în timpul redării video",
    "Load subtitles": "Încarcă subtitrări",
    "Subtitle file too large": "Fișierul de subtitrări este prea mare",
    "No readable subtitles": "Nu există subtitrări care pot fi citite",
    "Remove subtitles": "Elimină subtitrările",
    "Subtitle delay": "Decalaj subtitrare",
    "Exit full screen": "Ieși din ecran complet",
    "File manager actions": "Acțiuni în managerul de fișiere",
    "Add Play, Enqueue and Play next to Nautilus, Dolphin and Thunar.": "Adaugă acțiuni de redare și adăugare în coadă în Nautilus, Dolphin și Thunar.",
    "Gapless playback": "Redare fără pauze",
    "Mono output": "Ieșire mono",
    "Output buffer": "Tampon de ieșire",
    "Play consecutive local tracks without a gap when crossfade is off.": "Redă piesele locale consecutive fără pauze dacă suprapunerea este dezactivată.",
    "Apply to the next output stream on supported devices.": "Se aplică următorului flux audio pe dispozitivele compatibile.",
    "Portable device": "Dispozitiv portabil",
    "Send to": "Trimite către",
    "Podcasts": "Podcasturi",
}


def extend_catalog(translations):
    translations["ro"] = "|".join(EXTRA_RO[key] for key in translations["en"].split("|"))
    extend(translations)


extend(
    {
        "en": "Check for updates now|Up to date",
        "ro": "Verifică actualizările acum|Versiunea este la zi",
        "de": "Jetzt nach Updates suchen|Auf dem neuesten Stand",
        "es": "Buscar actualizaciones ahora|Versión actualizada",
        "fr": "Rechercher des mises à jour maintenant|À jour",
        "it": "Controlla aggiornamenti ora|Versione aggiornata",
        "pt": "Procurar atualizações agora|Versão atualizada",
        "ru": "Проверить обновления сейчас|Установлена последняя версия",
        "zh": "立即检查更新|已是最新版本",
        "ja": "今すぐ更新を確認|最新バージョンです",
        "ar": "تحقق من التحديثات الآن|الإصدار محدّث",
        "hi": "अभी अपडेट जाँचें|नवीनतम संस्करण स्थापित है",
    }
)

extend_catalog(
    {
        "en": "Browse album covers|Library preferences|Albums|Album, artist or codec|Search within album|Title format|Invalid title format at character|Location|Codec|File size (bytes)|Lossless|Composer|Podcast|Podcast feed|Episode ID|Yes|No|Remember searches for each view|Expire history after (days)|Only recent history expires. Ratings and play counts are kept.|Built-in|Insert field|Example|Use brackets for optional fields. An empty title uses the filename.|Literal brackets and percent sign|Without tags",
        "de": "Albumcover durchsuchen|Bibliothekseinstellungen|Alben|Album, Künstler oder Codec|Im Album suchen|Titelformat|Ungültiges Titelformat an Zeichen|Speicherort|Codec|Dateigröße (Bytes)|Verlustfrei|Komponist|Podcast|Podcast-Feed|Folgen-ID|Ja|Nein|Suche pro Ansicht merken|Verlauf löschen nach (Tagen)|Nur der Verlauf verfällt. Bewertungen und Wiedergabezähler bleiben erhalten.|Integriert|Feld einfügen|Beispiel|Optionale Felder in Klammern setzen. Bei leerem Titel gilt der Dateiname.|Klammern und Prozentzeichen als Text|Ohne Tags",
        "es": "Explorar portadas|Preferencias de biblioteca|Álbumes|Álbum, artista o códec|Buscar en el álbum|Formato del título|Formato de título incorrecto en el carácter|Ubicación|Códec|Tamaño (bytes)|Sin pérdida|Compositor|Pódcast|Fuente de pódcast|ID del episodio|Sí|No|Recordar búsquedas por vista|Borrar historial tras (días)|Solo caduca el historial reciente. Se conservan las valoraciones y los recuentos.|Integrado|Insertar campo|Ejemplo|Use corchetes para campos opcionales. Un título vacío usa el nombre del archivo.|Corchetes y porcentaje literales|Sin etiquetas",
        "fr": "Parcourir les pochettes|Préférences de la bibliothèque|Albums|Album, artiste ou codec|Chercher dans l’album|Format du titre|Format du titre incorrect au caractère|Emplacement|Codec|Taille (octets)|Sans perte|Compositeur|Podcast|Flux de podcast|ID de l’épisode|Oui|Non|Mémoriser les recherches par vue|Effacer l’historique après (jours)|Seul l’historique récent expire. Les notes et compteurs sont conservés.|Intégré|Insérer un champ|Exemple|Mettre les champs facultatifs entre crochets. Un titre vide utilise le nom du fichier.|Crochets et pourcentage littéraux|Sans balises",
        "it": "Sfoglia copertine|Preferenze della raccolta|Album|Album, artista o codec|Cerca nell’album|Formato del titolo|Formato del titolo non valido al carattere|Posizione|Codec|Dimensione (byte)|Senza perdita|Compositore|Podcast|Feed podcast|ID episodio|Sì|No|Ricorda le ricerche per vista|Cancella cronologia dopo (giorni)|Scade solo la cronologia recente. Voti e conteggi restano salvati.|Integrato|Inserisci campo|Esempio|Usa parentesi quadre per i campi facoltativi. Se il titolo è vuoto si usa il nome del file.|Parentesi e percentuale letterali|Senza tag",
        "pt": "Explorar capas|Preferências da biblioteca|Álbuns|Álbum, artista ou codec|Pesquisar no álbum|Formato do título|Formato de título inválido no caractere|Localização|Codec|Tamanho (bytes)|Sem perdas|Compositor|Podcast|Feed de podcast|ID do episódio|Sim|Não|Lembrar pesquisas por vista|Expirar histórico após (dias)|Só o histórico recente expira. Avaliações e contagens são mantidas.|Integrado|Inserir campo|Exemplo|Use colchetes nos campos opcionais. Um título vazio usa o nome do arquivo.|Colchetes e porcentagem literais|Sem etiquetas",
        "ru": "Обзор обложек|Настройки медиатеки|Альбомы|Альбом, исполнитель или кодек|Поиск в альбоме|Формат названия|Ошибка формата названия на символе|Расположение|Кодек|Размер (байт)|Без потерь|Композитор|Подкаст|Лента подкаста|ID выпуска|Да|Нет|Запоминать поиск для каждого вида|Очищать историю через (дней)|Удаляется только история. Оценки и счётчики сохраняются.|Встроенный|Вставить поле|Пример|Необязательные поля заключайте в квадратные скобки. Вместо пустого названия берётся имя файла.|Скобки и знак процента как текст|Без тегов",
        "zh": "浏览专辑封面|媒体库首选项|专辑|专辑、艺术家或编解码器|在专辑内搜索|标题格式|标题格式错误，字符位置|位置|编解码器|文件大小（字节）|无损|作曲者|播客|播客源|单集 ID|是|否|记住每个视图的搜索|历史保留天数|仅清除近期历史，保留评分和播放次数。|内置|插入字段|示例|可选字段请加方括号。标题为空时使用文件名。|显示原始方括号和百分号|无标签",
        "ja": "アルバムカバーを参照|ライブラリ設定|アルバム|アルバム、アーティスト、コーデック|アルバム内を検索|タイトル形式|タイトル形式が不正な文字位置|場所|コーデック|ファイルサイズ（バイト）|可逆圧縮|作曲者|ポッドキャスト|ポッドキャストフィード|エピソードID|はい|いいえ|表示ごとに検索を記憶|履歴の保存日数|最近の履歴のみ削除します。評価と再生回数は残ります。|内蔵|フィールドを挿入|例|任意の項目は角括弧で囲みます。空のタイトルにはファイル名を使います。|角括弧とパーセントをそのまま表示|タグなし",
        "ar": "تصفح أغلفة الألبومات|تفضيلات المكتبة|الألبومات|ألبوم أو فنان أو ترميز|بحث داخل الألبوم|تنسيق العنوان|خطأ في تنسيق العنوان عند الحرف|الموقع|الترميز|حجم الملف بالبايت|بلا فقد|الملحن|بودكاست|خلاصة البودكاست|معرّف الحلقة|نعم|لا|تذكر البحث لكل عرض|حذف السجل بعد عدد أيام|تنتهي صلاحية السجل الحديث فقط. تبقى التقييمات وعدادات التشغيل.|مدمج|إدراج حقل|مثال|ضع الحقول الاختيارية بين معقوفين. يستخدم اسم الملف عند فراغ العنوان.|المعقوفان وعلامة النسبة كنص|بلا وسوم",
        "hi": "एल्बम कवर देखें|लाइब्रेरी की प्राथमिकताएँ|एल्बम|एल्बम, कलाकार या कोडेक|एल्बम में खोजें|शीर्षक का प्रारूप|इस अक्षर पर शीर्षक प्रारूप अमान्य है|स्थान|कोडेक|फ़ाइल आकार (बाइट)|दोषरहित|संगीतकार|पॉडकास्ट|पॉडकास्ट फ़ीड|एपिसोड आईडी|हाँ|नहीं|हर दृश्य की खोज याद रखें|इतने दिनों बाद इतिहास हटाएँ|केवल हाल का इतिहास हटेगा। रेटिंग और चलाने की गिनती बची रहेगी।|अंतर्निहित|फ़ील्ड जोड़ें|उदाहरण|वैकल्पिक फ़ील्ड के लिए वर्ग कोष्ठक लगाएँ। खाली शीर्षक की जगह फ़ाइल नाम दिखेगा।|कोष्ठक और प्रतिशत चिह्न जस के तस|बिना टैग",
    }
)

extend_catalog(
    {
        "en": "Subscriptions|Subscribe…|Subscribe using a podcast feed URL.|Podcast feed URL|Invalid podcast feed|Feed too large|Episode|Episodes|No playable episodes|Published|Resume|Enqueue|Refresh|Refresh all|Refresh interval|Refresh on startup|Manual refresh|Every hour|Every 6 hours|Daily|Refreshing…|Refresh failed|Remove this subscription and keep downloaded files?",
        "de": "Abonnements|Abonnieren…|Per Podcast-Feed-URL abonnieren.|Podcast-Feed-URL|Ungültiger Podcast-Feed|Feed zu groß|Folge|Folgen|Keine abspielbaren Folgen|Veröffentlicht|Fortsetzen|Einreihen|Aktualisieren|Alle aktualisieren|Aktualisierungsintervall|Beim Start aktualisieren|Manuell aktualisieren|Stündlich|Alle 6 Stunden|Täglich|Aktualisierung…|Aktualisierung fehlgeschlagen|Abo entfernen und Downloads behalten?",
        "es": "Suscripciones|Suscribirse…|Suscribirse con la URL de una fuente de pódcast.|URL de la fuente|Fuente no válida|Fuente demasiado grande|Episodio|Episodios|No hay episodios reproducibles|Publicado|Reanudar|Encolar|Actualizar|Actualizar todo|Intervalo de actualización|Actualizar al iniciar|Actualización manual|Cada hora|Cada 6 horas|A diario|Actualizando…|Error al actualizar|¿Quitar la suscripción y conservar las descargas?",
        "fr": "Abonnements|S’abonner…|S’abonner avec l’URL d’un flux de podcast.|URL du flux|Flux de podcast invalide|Flux trop volumineux|Épisode|Épisodes|Aucun épisode lisible|Publié|Reprendre|Mettre en file|Actualiser|Tout actualiser|Intervalle d’actualisation|Actualiser au démarrage|Actualisation manuelle|Toutes les heures|Toutes les 6 heures|Chaque jour|Actualisation…|Échec de l’actualisation|Supprimer cet abonnement et garder les fichiers téléchargés ?",
        "it": "Iscrizioni|Iscriviti…|Iscriviti tramite l’URL del feed podcast.|URL del feed podcast|Feed non valido|Feed troppo grande|Episodio|Episodi|Nessun episodio riproducibile|Pubblicato|Riprendi|Accoda|Aggiorna|Aggiorna tutto|Intervallo di aggiornamento|Aggiorna all’avvio|Aggiornamento manuale|Ogni ora|Ogni 6 ore|Ogni giorno|Aggiornamento…|Aggiornamento non riuscito|Rimuovere l’iscrizione e conservare i file scaricati?",
        "pt": "Assinaturas|Assinar…|Assinar com o URL do feed de podcast.|URL do feed|Feed inválido|Feed muito grande|Episódio|Episódios|Nenhum episódio disponível para reprodução|Publicado|Retomar|Enfileirar|Atualizar|Atualizar tudo|Intervalo de atualização|Atualizar ao iniciar|Atualização manual|A cada hora|A cada 6 horas|Diariamente|Atualizando…|Falha ao atualizar|Remover assinatura e manter arquivos baixados?",
        "ru": "Подписки|Подписаться…|Подписаться по адресу ленты подкаста.|Адрес ленты|Неверная лента|Лента слишком велика|Выпуск|Выпуски|Нет доступных выпусков|Опубликовано|Продолжить|В очередь|Обновить|Обновить всё|Интервал обновления|Обновлять при запуске|Обновление вручную|Каждый час|Каждые 6 часов|Ежедневно|Обновление…|Ошибка обновления|Удалить подписку и оставить загруженные файлы?",
        "zh": "订阅|订阅…|通过播客源网址订阅。|播客源网址|播客源无效|源过大|单集|各集|没有可播放的单集|已发布|继续播放|加入队列|刷新|全部刷新|刷新间隔|启动时刷新|手动刷新|每小时|每 6 小时|每天|正在刷新…|刷新失败|取消订阅并保留下载的文件？",
        "ja": "購読一覧|購読…|ポッドキャストのフィードURLで購読します。|フィードURL|無効なフィード|フィードが大きすぎます|エピソード|エピソード一覧|再生可能なエピソードがありません|公開日|再開|キューに追加|更新|すべて更新|更新間隔|起動時に更新|手動更新|毎時|6時間ごと|毎日|更新中…|更新失敗|ダウンロードしたファイルを残して購読を解除しますか？",
        "ar": "الاشتراكات|اشتراك…|اشترك برابط خلاصة البودكاست.|رابط الخلاصة|خلاصة غير صالحة|الخلاصة كبيرة جدًا|حلقة|الحلقات|لا حلقات قابلة للتشغيل|تاريخ النشر|استئناف|إضافة للطابور|تحديث|تحديث الكل|فاصل التحديث|تحديث عند البدء|تحديث يدوي|كل ساعة|كل ٦ ساعات|يوميًا|جارٍ التحديث…|فشل التحديث|إلغاء الاشتراك والاحتفاظ بالملفات المنزلة؟",
        "hi": "सदस्यताएँ|सदस्यता लें…|पॉडकास्ट फ़ीड के यूआरएल से सदस्यता लें।|फ़ीड यूआरएल|अमान्य फ़ीड|फ़ीड बहुत बड़ी है|एपिसोड|सभी एपिसोड|चलाने योग्य एपिसोड नहीं हैं|प्रकाशित|फिर से चलाएँ|कतार में जोड़ें|ताज़ा करें|सब ताज़ा करें|ताज़ा करने का अंतराल|शुरू होने पर ताज़ा करें|खुद ताज़ा करें|हर घंटे|हर ६ घंटे|रोज़|ताज़ा हो रहा है…|ताज़ा करना विफल|सदस्यता हटाकर डाउनलोड की गई फ़ाइलें रखें?",
    }
)

extend_catalog(
    {
        "en": "Auto-download|Download latest|Manual only|Download folder|Download folder…|Download|Downloads|Progress|Retry|Queued|Downloading|Downloaded|Download failed|Interrupted|Remove from history|Removing a history entry keeps the downloaded file.|Files stay on disk.",
        "de": "Automatischer Download|Neueste Folge laden|Nur manuell|Downloadordner|Downloadordner…|Herunterladen|Downloads|Fortschritt|Erneut versuchen|Eingereiht|Wird geladen|Heruntergeladen|Download fehlgeschlagen|Unterbrochen|Aus Verlauf entfernen|Beim Entfernen bleibt die Datei erhalten.|Dateien bleiben auf dem Datenträger.",
        "es": "Descarga automática|Descargar el último|Solo manual|Carpeta de descargas|Carpeta de descargas…|Descargar|Descargas|Progreso|Reintentar|En cola|Descargando|Descargado|Error de descarga|Interrumpido|Quitar del historial|Al quitar una entrada se conserva el archivo descargado.|Los archivos permanecen en el disco.",
        "fr": "Téléchargement automatique|Télécharger le dernier|Manuel uniquement|Dossier de téléchargement|Dossier de téléchargement…|Télécharger|Téléchargements|Progression|Réessayer|En attente|Téléchargement|Téléchargé|Échec du téléchargement|Interrompu|Retirer de l’historique|Le retrait conserve le fichier téléchargé.|Les fichiers restent sur le disque.",
        "it": "Download automatico|Scarica ultimo episodio|Solo manuale|Cartella di download|Cartella di download…|Scarica|Download|Avanzamento|Riprova|In coda|Download in corso|Scaricato|Download non riuscito|Interrotto|Rimuovi dalla cronologia|La rimozione conserva il file scaricato.|I file restano sul disco.",
        "pt": "Download automático|Baixar mais recente|Só manual|Pasta de downloads|Pasta de downloads…|Baixar|Downloads|Progresso|Tentar novamente|Na fila|Baixando|Baixado|Falha no download|Interrompido|Remover do histórico|Remover a entrada mantém o arquivo baixado.|Os arquivos ficam no disco.",
        "ru": "Автозагрузка|Загрузить последний|Только вручную|Папка загрузок|Папка загрузок…|Загрузить|Загрузки|Ход выполнения|Повторить|В очереди|Загрузка|Загружено|Ошибка загрузки|Прервано|Убрать из истории|При удалении записи файл сохраняется.|Файлы остаются на диске.",
        "zh": "自动下载|下载最新一集|仅手动|下载文件夹|下载文件夹…|下载|下载列表|进度|重试|已排队|正在下载|已下载|下载失败|已中断|从历史记录移除|移除记录会保留下载的文件。|文件保留在磁盘上。",
        "ja": "自動ダウンロード|最新話をダウンロード|手動のみ|保存先フォルダー|保存先フォルダー…|ダウンロード|ダウンロード一覧|進行状況|再試行|待機中|ダウンロード中|ダウンロード済み|ダウンロード失敗|中断|履歴から削除|履歴から削除してもファイルは残ります。|ファイルはディスクに残ります。",
        "ar": "تنزيل تلقائي|تنزيل الأحدث|يدوي فقط|مجلد التنزيل|مجلد التنزيل…|تنزيل|التنزيلات|التقدم|إعادة المحاولة|في الطابور|جارٍ التنزيل|تم التنزيل|فشل التنزيل|انقطع|إزالة من السجل|يبقى الملف المنزل عند إزالة السجل.|تبقى الملفات على القرص.",
        "hi": "स्वतः डाउनलोड|नवीनतम डाउनलोड करें|केवल मैन्युअल|डाउनलोड फ़ोल्डर|डाउनलोड फ़ोल्डर…|डाउनलोड करें|डाउनलोड|प्रगति|फिर कोशिश करें|कतार में|डाउनलोड हो रहा है|डाउनलोड हो गया|डाउनलोड विफल|बाधित|इतिहास से हटाएँ|इतिहास से हटाने पर डाउनलोड की गई फ़ाइल बनी रहेगी।|फ़ाइलें डिस्क पर रहेंगी।",
    }
)

extend_catalog(
    {
        "en": "Portable devices|Device folder|Add folder…|Forget|Forget this device? Files stay on disk.|Checked playlists|All except checked playlists|Selected tracks only|Selection changed. Preview again.|Sync selection|Include current queue|Transfer queue|Existing files stay on the device. Nothing is deleted.|Size|Copy|Copied|Checking files…",
        "de": "Tragbare Geräte|Geräteordner|Ordner hinzufügen…|Vergessen|Gerät vergessen? Dateien bleiben erhalten.|Markierte Wiedergabelisten|Alle außer markierten Listen|Nur ausgewählte Titel|Auswahl geändert. Vorschau erneuern.|Auswahl synchronisieren|Aktuelle Warteschlange einbeziehen|Übertragungsliste|Vorhandene Dateien bleiben auf dem Gerät. Nichts wird gelöscht.|Größe|Kopieren|Kopiert|Dateien prüfen…",
        "es": "Dispositivos portátiles|Carpeta del dispositivo|Añadir carpeta…|Olvidar|¿Olvidar dispositivo? Los archivos se conservan.|Listas marcadas|Todas salvo las marcadas|Solo pistas seleccionadas|La selección cambió. Repita la vista previa.|Sincronizar selección|Incluir la cola actual|Cola de transferencias|Los archivos se conservan en el dispositivo. No se elimina nada.|Tamaño|Copiar|Copiado|Verificando archivos…",
        "fr": "Appareils portables|Dossier de l’appareil|Ajouter un dossier…|Oublier|Oublier cet appareil ? Les fichiers sont conservés.|Listes cochées|Toutes sauf les listes cochées|Titres sélectionnés uniquement|Sélection modifiée. Relancer l’aperçu.|Synchroniser la sélection|Inclure la file actuelle|File de transfert|Les fichiers restent sur l’appareil. Aucune suppression.|Taille|Copier|Copié|Vérification des fichiers…",
        "it": "Dispositivi portatili|Cartella del dispositivo|Aggiungi cartella…|Dimentica|Dimenticare il dispositivo? I file restano sul disco.|Playlist spuntate|Tutte tranne quelle spuntate|Solo brani selezionati|Selezione cambiata. Ripeti l’anteprima.|Sincronizza selezione|Includi coda attuale|Coda di trasferimento|I file restano sul dispositivo. Nessun file verrà eliminato.|Dimensione|Copia|Copiato|Verifica dei file…",
        "pt": "Dispositivos portáteis|Pasta do dispositivo|Adicionar pasta…|Esquecer|Esquecer este dispositivo? Os arquivos ficam no disco.|Listas marcadas|Todas exceto as marcadas|Somente faixas selecionadas|Seleção alterada. Visualize novamente.|Sincronizar seleção|Incluir fila atual|Fila de transferência|Os arquivos existentes ficam no dispositivo. Nada será excluído.|Tamanho|Copiar|Copiado|Verificando arquivos…",
        "ru": "Переносные устройства|Папка устройства|Добавить папку…|Забыть|Забыть устройство? Файлы останутся на диске.|Отмеченные плейлисты|Все, кроме отмеченных|Только выбранные треки|Выбор изменён. Повторите просмотр.|Синхронизировать выбранное|Включить текущую очередь|Очередь передачи|Файлы останутся на устройстве. Ничего не удаляется.|Размер|Копировать|Скопировано|Проверка файлов…",
        "zh": "便携设备|设备文件夹|添加文件夹…|忘记|忘记此设备？文件将保留在磁盘上。|勾选的播放列表|除勾选列表外的所有列表|仅选中的曲目|选择已更改，请重新预览。|同步所选内容|包含当前队列|传输队列|设备上的现有文件将保留，不会删除任何内容。|大小|复制|已复制|正在检查文件…",
        "ja": "携帯機器|機器のフォルダー|フォルダーを追加…|登録解除|登録を解除しますか？ファイルは残ります。|チェックしたプレイリスト|チェックしたリスト以外すべて|選択した曲のみ|選択が変わりました。再度プレビューしてください。|選択内容を同期|現在のキューを含める|転送キュー|既存ファイルは機器に残ります。削除は行いません。|サイズ|コピー|コピー済み|ファイルを確認中…",
        "ar": "أجهزة محمولة|مجلد الجهاز|إضافة مجلد…|نسيان|نسيان الجهاز؟ تبقى الملفات على القرص.|القوائم المؤشرة|الكل عدا القوائم المؤشرة|المقاطع المحددة فقط|تغير التحديد. أعد المعاينة.|مزامنة التحديد|تضمين الطابور الحالي|طابور النقل|تبقى الملفات الموجودة على الجهاز ولن يحذف شيء.|الحجم|نسخ|تم النسخ|جارٍ فحص الملفات…",
        "hi": "पोर्टेबल उपकरण|उपकरण फ़ोल्डर|फ़ोल्डर जोड़ें…|भूलें|उपकरण भूलें? फ़ाइलें बनी रहेंगी।|चिह्नित प्लेलिस्ट|चिह्नित प्लेलिस्ट के अलावा सभी|केवल चुने ट्रैक|चयन बदला है। फिर पूर्वावलोकन करें।|चयन सिंक करें|मौजूदा कतार शामिल करें|स्थानांतरण कतार|उपकरण की मौजूदा फ़ाइलें रहेंगी। कुछ नहीं हटेगा।|आकार|कॉपी करें|कॉपी किया|फ़ाइलें जाँची जा रही हैं…",
    }
)

extend_catalog(
    {
        "en": "Choose a mounted device folder.|Preview the files before copying.|Retry preview|Already on device|Device disconnected|Keep on device|Read-only folder|Source changed|Name conflict|Playlist incomplete|Not enough space|Transfer failed|pending|free|Static Modern skin|This skin requires scripts or unsupported features.",
        "de": "Ordner auf einem eingebundenen Gerät wählen.|Vor dem Kopieren Vorschau prüfen.|Vorschau wiederholen|Bereits auf dem Gerät|Gerät getrennt|Auf Gerät behalten|Schreibgeschützter Ordner|Quelle geändert|Namenskonflikt|Unvollständige Wiedergabeliste|Nicht genug Speicherplatz|Übertragung fehlgeschlagen|ausstehend|frei|Statischer Modern-Skin|Dieser Skin benötigt Skripte oder nicht unterstützte Funktionen.",
        "es": "Elija una carpeta de un dispositivo montado.|Revise los archivos antes de copiar.|Reintentar vista previa|Ya en el dispositivo|Dispositivo desconectado|Mantener en el dispositivo|Carpeta de solo lectura|Origen modificado|Conflicto de nombres|Lista incompleta|Espacio insuficiente|Error de transferencia|pendiente|libre|Tema Modern estático|Este tema requiere scripts o funciones no compatibles.",
        "fr": "Choisir un dossier sur un appareil monté.|Vérifier les fichiers avant la copie.|Relancer l’aperçu|Déjà sur l’appareil|Appareil déconnecté|Garder sur l’appareil|Dossier en lecture seule|Source modifiée|Conflit de noms|Liste incomplète|Espace insuffisant|Échec du transfert|en attente|libre|Thème Modern statique|Ce thème nécessite des scripts ou fonctions non pris en charge.",
        "it": "Scegli una cartella su un dispositivo montato.|Controlla i file prima di copiarli.|Ripeti anteprima|Già sul dispositivo|Dispositivo scollegato|Conserva sul dispositivo|Cartella in sola lettura|Origine modificata|Conflitto di nomi|Playlist incompleta|Spazio insufficiente|Trasferimento non riuscito|in attesa|libero|Tema Modern statico|Il tema richiede script o funzioni non supportate.",
        "pt": "Escolha uma pasta em um dispositivo montado.|Confira os arquivos antes de copiar.|Repetir prévia|Já no dispositivo|Dispositivo desconectado|Manter no dispositivo|Pasta somente leitura|Origem alterada|Conflito de nomes|Lista incompleta|Espaço insuficiente|Falha na transferência|pendente|livre|Tema Modern estático|O tema requer scripts ou recursos não suportados.",
        "ru": "Выберите папку на подключённом устройстве.|Проверьте файлы перед копированием.|Повторить просмотр|Уже на устройстве|Устройство отключено|Оставить на устройстве|Папка только для чтения|Источник изменён|Конфликт имён|Неполный плейлист|Недостаточно места|Ошибка передачи|ожидает|свободно|Статичная обложка Modern|Нужны скрипты или неподдерживаемые функции.",
        "zh": "选择已挂载设备上的文件夹。|复制前请预览文件。|重新预览|设备已有|设备已断开|保留在设备上|只读文件夹|源已更改|名称冲突|播放列表不完整|空间不足|传输失败|待处理|可用|静态 Modern 皮肤|此皮肤需要脚本或尚不支持的功能。",
        "ja": "マウント済み機器のフォルダーを選択してください。|コピー前にファイルを確認してください。|再プレビュー|機器に存在します|機器が切断されました|機器に残す|読み取り専用フォルダー|転送元が変更されました|名前の競合|不完全なプレイリスト|空き容量不足|転送失敗|保留中|空き|静的なModernスキン|このスキンにはスクリプトまたは未対応機能が必要です。",
        "ar": "اختر مجلدًا على جهاز موصول ومركب.|عاين الملفات قبل النسخ.|إعادة المعاينة|موجود على الجهاز|انقطع اتصال الجهاز|احتفظ به على الجهاز|مجلد للقراءة فقط|تغير المصدر|تعارض أسماء|قائمة ناقصة|المساحة غير كافية|فشل النقل|معلق|متاح|مظهر Modern ثابت|يتطلب المظهر سكربتات أو مزايا غير مدعومة.",
        "hi": "माउंट किए गए उपकरण का फ़ोल्डर चुनें।|कॉपी करने से पहले फ़ाइलें देखें।|फिर पूर्वावलोकन करें|उपकरण पर पहले से है|उपकरण का कनेक्शन टूट गया|उपकरण पर रखें|केवल पढ़ने वाला फ़ोल्डर|स्रोत बदल गया|नाम में टकराव|अधूरी प्लेलिस्ट|जगह कम है|स्थानांतरण विफल|लंबित|खाली|स्थिर Modern स्किन|इस स्किन के लिए स्क्रिप्ट या असमर्थित सुविधाएँ चाहिए।",
    }
)

extend_catalog(
    {
        "en": "Global shortcuts|Enable custom shortcuts|Keyboard|Register media keys|Use Ctrl, Alt, Meta or a function key. Backspace clears a shortcut.|Shortcut unavailable|Desktop shortcut permission unavailable or declined|Some shortcuts were not assigned by the desktop",
        "de": "Globale Tastenkürzel|Eigene Tastenkürzel aktivieren|Tastatur|Medientasten registrieren|Strg, Alt, Meta oder Funktionstaste verwenden. Rücktaste löscht das Kürzel.|Kürzel nicht verfügbar|Berechtigung für Desktop-Kürzel fehlt oder wurde verweigert|Einige Kürzel wurden vom Desktop nicht zugewiesen",
        "es": "Atajos globales|Activar atajos personalizados|Teclado|Registrar teclas multimedia|Use Ctrl, Alt, Meta o una tecla de función. Retroceso borra el atajo.|Atajo no disponible|Permiso de atajos de escritorio no disponible o denegado|El escritorio no asignó algunos atajos",
        "fr": "Raccourcis globaux|Activer les raccourcis personnalisés|Clavier|Enregistrer les touches multimédias|Utiliser Ctrl, Alt, Méta ou une touche de fonction. Retour arrière efface le raccourci.|Raccourci indisponible|Autorisation des raccourcis du bureau indisponible ou refusée|Le bureau n’a pas attribué certains raccourcis",
        "it": "Scorciatoie globali|Abilita scorciatoie personalizzate|Tastiera|Registra tasti multimediali|Usa Ctrl, Alt, Meta o un tasto funzione. Cancella la scorciatoia con Backspace.|Scorciatoia non disponibile|Autorizzazione per scorciatoie desktop assente o negata|Il desktop non ha assegnato alcune scorciatoie",
        "pt": "Atalhos globais|Ativar atalhos personalizados|Teclado|Registrar teclas multimídia|Use Ctrl, Alt, Meta ou uma tecla de função. Backspace apaga o atalho.|Atalho indisponível|Permissão para atalhos globais indisponível ou negada|O ambiente gráfico não atribuiu alguns atalhos",
        "ru": "Глобальные сочетания|Включить свои сочетания клавиш|Клавиатура|Назначить медиаклавиши|Используйте Ctrl, Alt, Meta или функциональную клавишу. Backspace очищает сочетание.|Сочетание недоступно|Разрешение на глобальные сочетания отсутствует или отклонено|Среда рабочего стола не назначила некоторые сочетания",
        "zh": "全局快捷键|启用自定义快捷键|键盘|注册媒体键|使用 Ctrl、Alt、Meta 或功能键。退格键清除快捷键。|快捷键不可用|桌面快捷键权限不可用或被拒绝|桌面未分配部分快捷键",
        "ja": "グローバルショートカット|独自のショートカットを有効化|キーボード|メディアキーを登録|Ctrl、Alt、Meta またはファンクションキーを使います。Backspace で解除します。|ショートカットを使用できません|デスクトップのショートカット権限がないか拒否されました|一部のショートカットが割り当てられませんでした",
        "ar": "اختصارات عامة|تفعيل اختصارات مخصصة|لوحة المفاتيح|تسجيل مفاتيح الوسائط|استخدم Ctrl أو Alt أو Meta أو مفتاح وظيفة. يمسح Backspace الاختصار.|الاختصار غير متاح|إذن اختصارات سطح المكتب غير متاح أو مرفوض|لم يعين سطح المكتب بعض الاختصارات",
        "hi": "वैश्विक शॉर्टकट|कस्टम शॉर्टकट चालू करें|कीबोर्ड|मीडिया कुंजियाँ पंजीकृत करें|Ctrl, Alt, Meta या फ़ंक्शन कुंजी दबाएँ। Backspace से शॉर्टकट हटेगा।|शॉर्टकट उपलब्ध नहीं|डेस्कटॉप शॉर्टकट की अनुमति उपलब्ध नहीं या अस्वीकृत|डेस्कटॉप ने कुछ शॉर्टकट निर्धारित नहीं किए",
    }
)

extend_catalog(
    {
        "en": "Show video on the first frame|Keep the video window open after playback|Stop playback when closing video|Keep the screen awake during video|Load subtitles|Subtitle file too large|No readable subtitles|Remove subtitles|Subtitle delay|Exit full screen",
        "de": "Video ab dem ersten Bild anzeigen|Videofenster nach Wiedergabe offen lassen|Beim Schließen des Videos stoppen|Bildschirm während des Videos aktiv halten|Untertitel laden|Untertiteldatei zu groß|Keine lesbaren Untertitel|Untertitel entfernen|Untertitelverzögerung|Vollbild verlassen",
        "es": "Mostrar vídeo desde el primer fotograma|Mantener la ventana abierta al finalizar|Detener al cerrar el vídeo|Mantener la pantalla activa durante el vídeo|Cargar subtítulos|Archivo de subtítulos demasiado grande|No hay subtítulos legibles|Quitar subtítulos|Retardo de subtítulos|Salir de pantalla completa",
        "fr": "Afficher la vidéo dès la première image|Garder la fenêtre vidéo ouverte après lecture|Arrêter la lecture à la fermeture de la vidéo|Garder l’écran allumé pendant la vidéo|Charger les sous-titres|Fichier de sous-titres trop volumineux|Aucun sous-titre lisible|Retirer les sous-titres|Décalage des sous-titres|Quitter le plein écran",
        "it": "Mostra video dal primo fotogramma|Mantieni la finestra video aperta dopo la riproduzione|Interrompi alla chiusura del video|Mantieni lo schermo acceso durante il video|Carica sottotitoli|File dei sottotitoli troppo grande|Nessun sottotitolo leggibile|Rimuovi sottotitoli|Ritardo sottotitoli|Esci da schermo intero",
        "pt": "Mostrar vídeo no primeiro quadro|Manter janela aberta após reprodução|Parar ao fechar o vídeo|Manter a tela ativa durante o vídeo|Carregar legendas|Arquivo de legendas muito grande|Nenhuma legenda legível|Remover legendas|Atraso das legendas|Sair da tela cheia",
        "ru": "Показать видео с первого кадра|Оставить окно видео открытым после просмотра|Остановить при закрытии видео|Не отключать экран при просмотре|Загрузить субтитры|Слишком большой файл субтитров|Нет читаемых субтитров|Убрать субтитры|Задержка субтитров|Выйти из полноэкранного режима",
        "zh": "从第一帧显示视频|播放结束后保持视频窗口打开|关闭视频时停止播放|播放视频时保持屏幕常亮|加载字幕|字幕文件过大|没有可读的字幕|移除字幕|字幕延迟|退出全屏",
        "ja": "最初のフレームから映像を表示|再生後も映像ウィンドウを開いておく|映像を閉じたら再生を停止|映像再生中は画面を消さない|字幕を読み込む|字幕ファイルが大きすぎます|読める字幕がありません|字幕を削除|字幕の遅延|全画面を終了",
        "ar": "عرض الفيديو من الإطار الأول|إبقاء نافذة الفيديو مفتوحة بعد التشغيل|إيقاف التشغيل عند إغلاق الفيديو|إبقاء الشاشة مضاءة أثناء الفيديو|تحميل الترجمة|ملف الترجمة كبير جدًا|لا توجد ترجمة مقروءة|إزالة الترجمة|تأخير الترجمة|الخروج من ملء الشاشة",
        "hi": "पहले फ़्रेम से वीडियो दिखाएँ|चलने के बाद वीडियो विंडो खुली रखें|वीडियो बंद करने पर चलाना रोकें|वीडियो के दौरान स्क्रीन चालू रखें|उपशीर्षक लोड करें|उपशीर्षक फ़ाइल बहुत बड़ी है|पढ़ने योग्य उपशीर्षक नहीं मिले|उपशीर्षक हटाएँ|उपशीर्षक विलंब|पूर्ण स्क्रीन छोड़ें",
    }
)

extend_catalog(
    {
        "en": "File manager actions|Add Play, Enqueue and Play next to Nautilus, Dolphin and Thunar.|Gapless playback|Mono output|Output buffer|Play consecutive local tracks without a gap when crossfade is off.|Apply to the next output stream on supported devices.|Portable device|Send to|Podcasts",
        "de": "Dateimanager-Aktionen|Abspielen, Einreihen und Als Nächstes in Nautilus, Dolphin und Thunar hinzufügen.|Lückenlose Wiedergabe|Monoausgabe|Ausgabepuffer|Lokale Titel bei deaktivierter Überblendung lückenlos abspielen.|Gilt auf unterstützten Geräten ab dem nächsten Ausgabestream.|Tragbares Gerät|Senden an|Podcasts",
        "es": "Acciones del gestor de archivos|Añadir Reproducir, Encolar y Reproducir después a Nautilus, Dolphin y Thunar.|Reproducción sin pausas|Salida mono|Búfer de salida|Reproducir pistas locales sin pausas al desactivar el fundido.|Se aplica al siguiente flujo en dispositivos compatibles.|Dispositivo portátil|Enviar a|Pódcasts",
        "fr": "Actions du gestionnaire de fichiers|Ajouter Lire, Mettre en file et Lire ensuite à Nautilus, Dolphin et Thunar.|Lecture sans interruption|Sortie mono|Tampon de sortie|Enchaîner les pistes locales sans pause si le fondu est désactivé.|S’applique au flux suivant sur les appareils compatibles.|Appareil portable|Envoyer vers|Podcasts",
        "it": "Azioni del gestore file|Aggiungi Riproduci, Accoda e Riproduci dopo a Nautilus, Dolphin e Thunar.|Riproduzione senza pause|Uscita mono|Buffer di uscita|Riproduci brani locali senza pause se la dissolvenza è disattivata.|Si applica al prossimo flusso sui dispositivi compatibili.|Dispositivo portatile|Invia a|Podcast",
        "pt": "Ações do gerenciador de arquivos|Adicionar Reproduzir, Enfileirar e Reproduzir a seguir ao Nautilus, Dolphin e Thunar.|Reprodução sem pausas|Saída mono|Buffer de saída|Reproduzir faixas locais sem pausas quando a transição estiver desativada.|Aplicar ao próximo fluxo em dispositivos compatíveis.|Dispositivo portátil|Enviar para|Podcasts",
        "ru": "Действия файлового менеджера|Добавить Воспроизвести, В очередь и Играть следующим в Nautilus, Dolphin и Thunar.|Воспроизведение без пауз|Моновыход|Буфер вывода|Играть местные треки без пауз при отключённом плавном переходе.|Применить к следующему потоку на совместимых устройствах.|Переносное устройство|Отправить на|Подкасты",
        "zh": "文件管理器操作|为 Nautilus、Dolphin 和 Thunar 添加播放、加入队列及下一首播放。|无缝播放|单声道输出|输出缓冲区|关闭交叉淡化时连续播放本地曲目，不留间隔。|在支持的设备上对下一输出流生效。|便携设备|发送到|播客",
        "ja": "ファイルマネージャーの操作|Nautilus、Dolphin、Thunar に再生、キューに追加、次に再生を追加します。|ギャップレス再生|モノラル出力|出力バッファー|クロスフェードが無効なときローカル曲を切れ目なく再生します。|対応機器で次の出力ストリームに適用します。|携帯機器|送信先|ポッドキャスト",
        "ar": "إجراءات مدير الملفات|إضافة التشغيل والإدراج في الطابور والتشغيل تاليًا إلى Nautilus وDolphin وThunar.|تشغيل متصل|خرج أحادي|مخزن الخرج المؤقت|تشغيل المقاطع المحلية بلا فاصل عند تعطيل التلاشي المتداخل.|ينطبق على تدفق الخرج التالي في الأجهزة المدعومة.|جهاز محمول|إرسال إلى|بودكاست",
        "hi": "फ़ाइल प्रबंधक क्रियाएँ|Nautilus, Dolphin और Thunar में चलाएँ, कतार में जोड़ें और अगला चलाएँ जोड़ें।|बिना विराम प्लेबैक|मोनो आउटपुट|आउटपुट बफ़र|क्रॉसफ़ेड बंद होने पर स्थानीय ट्रैक बिना विराम चलाएँ।|समर्थित उपकरणों पर अगली आउटपुट स्ट्रीम में लागू करें।|पोर्टेबल उपकरण|यहाँ भेजें|पॉडकास्ट",
    }
)

extend(
    {
        "en": "Sleep timer|Tempo ×|Pitch ±|Stereo ×|Reverb %|Compressor %|Limiter dB|Genre → EQ|Crossfade ≈",
        "ro": "Temporizator de oprire|Viteză ×|Înălțime ±|Lățime stereo ×|Reverberație %|Compresor %|Limitator dB|Gen → EQ|Tranziție la putere constantă",
        "de": "Einschlaftimer|Tempo ×|Tonhöhe ±|Stereobreite ×|Hall %|Kompressor %|Begrenzer dB|Genre → EQ|Leistungskonstante Überblendung",
        "es": "Temporizador de apagado|Velocidad ×|Tono ±|Anchura estéreo ×|Reverberación %|Compresor %|Limitador dB|Género → EQ|Fundido a potencia constante",
        "fr": "Minuterie d’arrêt|Vitesse ×|Hauteur ±|Largeur stéréo ×|Réverbération %|Compresseur %|Limiteur dB|Genre → EQ|Fondu à puissance constante",
        "it": "Timer di spegnimento|Velocità ×|Tonalità ±|Ampiezza stereo ×|Riverbero %|Compressore %|Limitatore dB|Genere → EQ|Dissolvenza a potenza costante",
        "pt": "Temporizador de desligamento|Velocidade ×|Tom ±|Largura estéreo ×|Reverberação %|Compressor %|Limitador dB|Gênero → EQ|Transição com potência constante",
        "ru": "Таймер сна|Темп ×|Высота тона ±|Ширина стерео ×|Реверберация %|Компрессор %|Лимитер дБ|Жанр → EQ|Переход с постоянной мощностью",
        "zh": "睡眠定时器|速度 ×|音高 ±|立体声宽度 ×|混响 %|压缩器 %|限幅器 dB|流派 → EQ|等功率淡化",
        "ja": "スリープタイマー|速度 ×|音程 ±|ステレオ幅 ×|リバーブ %|コンプレッサー %|リミッター dB|ジャンル → EQ|等電力クロスフェード",
        "ar": "مؤقت النوم|السرعة ×|حدة الصوت ±|عرض الستيريو ×|الصدى %|الضاغط %|المحدد ديسيبل|النوع ← EQ|تداخل بقدرة ثابتة",
        "hi": "स्लीप टाइमर|गति ×|स्वर ±|स्टीरियो चौड़ाई ×|गूँज %|कंप्रेसर %|लिमिटर dB|शैली → EQ|स्थिर शक्ति क्रॉसफ़ेड",
    }
)

extend(
    {
        "en": "Brightness|Contrast|Saturation|Zoom %|Crop %|Rotation °|Software decoding",
        "ro": "Luminozitate|Contrast|Saturație|Mărire %|Decupare %|Rotire °|Decodare software",
        "de": "Helligkeit|Kontrast|Sättigung|Zoom %|Beschnitt %|Drehung °|Software-Dekodierung",
        "es": "Brillo|Contraste|Saturación|Ampliación %|Recorte %|Rotación °|Decodificación por software",
        "fr": "Luminosité|Contraste|Saturation|Zoom %|Recadrage %|Rotation °|Décodage logiciel",
        "it": "Luminosità|Contrasto|Saturazione|Zoom %|Ritaglio %|Rotazione °|Decodifica software",
        "pt": "Brilho|Contraste|Saturação|Ampliação %|Corte %|Rotação °|Decodificação por software",
        "ru": "Яркость|Контраст|Насыщенность|Масштаб %|Обрезка %|Поворот °|Программное декодирование",
        "zh": "亮度|对比度|饱和度|缩放 %|裁剪 %|旋转 °|软件解码",
        "ja": "明るさ|コントラスト|彩度|ズーム %|切り抜き %|回転 °|ソフトウェアデコード",
        "ar": "السطوع|التباين|التشبع|التكبير %|القص %|الدوران °|فك الترميز برمجيًا",
        "hi": "चमक|कंट्रास्ट|संतृप्ति|ज़ूम %|कटाई %|घुमाव °|सॉफ़्टवेयर डिकोडिंग",
    }
)

extend(
    {
        "en": "Edit",
        "ro": "Editează",
        "de": "Bearbeiten",
        "es": "Editar",
        "fr": "Modifier",
        "it": "Modifica",
        "pt": "Editar",
        "ru": "Изменить",
        "zh": "编辑",
        "ja": "編集",
        "ar": "تعديل",
        "hi": "संपादित करें",
    }
)
