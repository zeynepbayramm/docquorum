# Kullanım kılavuzu

DocQuorum, PDF belgelerini sizin yerinize okur. Uygulamayı http://localhost:8501 adresinde açın. Her ekranda bir örnek dosya bulunur; kendi belgeniz olmadan da deneyebilirsiniz.

## Extract: belgeden bilgi çıkarma

1. **Invoice** (fatura) veya **Application form** (başvuru formu) seçin.
2. PDF, tarama veya fotoğraf yükleyin ya da örnek dosyayı işaretleyin.
3. **Quick** (tek ajan) seçili kalabilir. Üç ajanı karşılaştırmak için **Thorough** seçin. Testlerimizde ikisi aynı doğruluktaydı, ama Thorough belge başına birkaç dakika sürebilir.
4. **Extract data** düğmesine basın. İlk çalıştırma, model yüklendiği için daha uzun sürer.

Kısa bir özet ve değer tablosu göreceksiniz. Tablo belgeyle karşılaştırılır, özet karşılaştırılmaz; bu yüzden tabloyu esas alın. Üç şeye dikkat edin:

- **Sarı kutular**, tutmayan bir toplam gibi belgenin kendisindeki sorunları bildirir.
- **Please check**, sistemin en az emin olduğu değerleri listeler. Bunları belgeyle karşılaştırın.
- **"not in the document"**, belgede bu bilginin bulunamadığı anlamına gelir.

Kanıtları ve Thorough modunda ajanların nerede ayrıştığını görmek için **What each agent answered** bölümünü açın. Birleştirme yöntemi yalnızca Thorough modunda geçerlidir, varsayılan ayarda kalabilir.

## Review: kontrol ve onay

Emin olunmayan değerleri veya başka sorunları olan belgeler burada bekler. Belgenin metnini açın, alanlarla karşılaştırın, yanlış olanı düzeltip **Approve** düğmesine basın. *please check* yazan alanlar emin olunmayanlardır. Uygulama neyi değiştirdiğinizi hatırlar; liste Reports ekranının en altındadır.

## Ask: belgelere soru sorma

1. PDF yükleyip **Add to the library** düğmesine basın.
2. Sorunuzu Türkçe veya İngilizce yazıp **Ask** düğmesine basın.

Cevabın altında dayandığı bölümler sayfa numarasıyla gösterilir. Cevap belgelerde yoksa uygulama bunu söyler.

## Study: ders notundan kısa sınav

1. Notlarınızı yükleyin ve soru sayısını seçin.
2. **Create quiz** ile soruları oluşturun, yanıtlayın ve **Check answers** ile kontrol edin.

Her çözümde dayandığı cümle ve sayfa yer alır. Uzun notlarda sorular, belgeye yayılmış sayfalardan hazırlanır.

## Reports: raporlar

İşlenen bütün belgeler burada toplanır: aylık toplamlar, yaklaşan ödemeler ve tam listeler. Tabloyu indirmek için üzerine gelip indirme düğmesini kullanın. Aynı belgeyi yeniden işlerseniz eski sonucun yerine yenisi geçer.

## Sorun çıkarsa

| Mesaj | Ne yapmalı |
|---|---|
| Is Ollama running? | Ollama'yı başlatıp yeniden deneyin. |
| needs Tesseract | Dosya bir tarama veya fotoğraf. README'de anlatıldığı gibi metin tanımayı kurun. |
| No text could be read | Görüntü boş ya da çok bulanık. Daha net bir görüntü deneyin. |
| password protected | Belgenin parolasız bir kopyasını kaydedin. |
| model stopped working | Sonuç kullanılabilir, ama ajanların ayrıştığı değerleri kontrol edin. |
| too long | PDF'i daha kısa dosyalara bölün. |

Modeller hata yapabilir. Önemli değerleri kullanmadan önce belgeyle karşılaştırın.
