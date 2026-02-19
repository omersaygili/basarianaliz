import pandas as pd
import numpy as np

def main():

    input_file_path = r"C:\Users\Omer Saygili\Downloads\mldatasource.csv"
    output_file_path = r"C:\Users\Omer Saygili\Downloads\weight.xlsx"

    print(f"Dosya okunuyor: {input_file_path}")

    try:
        data = pd.read_csv(input_file_path, encoding='ISO-8859-1', delimiter=';')

        # -------------------------------------------------
        # VERİ TEMİZLİĞİ
        # -------------------------------------------------
        data['Kazanan atin agf sirasi'] = data['Kazanan atin agf sirasi'].fillna(1)
        data['tahmin ettigi at sayisi'] = data['tahmin ettigi at sayisi'].fillna(1)
        data['kacinci siradan tahmin etti'] = data['kacinci siradan tahmin etti'].fillna(1)
        data['kazanan ati bIldi mi'] = data['kazanan ati bIldi mi'].astype(str).str.lower().str.strip()

        # -------------------------------------------------
        # AKILLI YARIŞ BAZLI PUAN
        # -------------------------------------------------
        def calculate_raw_score(row):

            predicted_correctly = row['kazanan ati bIldi mi']
            r_agf = max(1, float(row['Kazanan atin agf sirasi']))
            n_h = max(1, float(row['tahmin ettigi at sayisi']))
            p_rank = max(1, float(row['kacinci siradan tahmin etti']))

            secicilik = 1 / n_h
            zorluk = 1 + (r_agf / 10)
            sira_etkisi = (4 - p_rank) if p_rank <= 3 else 0

            if predicted_correctly == 'yes':
                surpriz_bonus = (r_agf / 5) * secicilik if r_agf >= 5 else 0
                return zorluk * sira_etkisi * (1 + surpriz_bonus) * (1 + secicilik)

            elif predicted_correctly == 'no':
                if r_agf <= 2:
                    temel_ceza = 3.5
                elif r_agf <= 4:
                    temel_ceza = 2.0
                elif r_agf <= 7:
                    temel_ceza = 1.2
                else:
                    temel_ceza = 0.6

                kalabalik_cezasi = 1 + (n_h - 1) * 0.15
                cesaret_indirimi = 0.7 if n_h == 1 else 1

                return -temel_ceza * kalabalik_cezasi * cesaret_indirimi

            return 0

        print("Akıllı puanlar hesaplanıyor...")
        data['Raw_Score'] = data.apply(calculate_raw_score, axis=1)

        # -------------------------------------------------
        # 🆕 AYNI YARIŞ BONUSU
        # -------------------------------------------------
        race_cols = [
            'Tarih', 'Sehir', 'Pist Turu', 'Mesafe',
            'Pis durumu', 'At Turu', 'Kosu Turu',
            'Kazanan atin agf sirasi'
        ]

        data['Race_ID'] = data[race_cols].astype(str).agg('|'.join, axis=1)

        race_stats = data.groupby('Race_ID').agg(
            Toplam_Yorumcu=('Yorumcu', 'count'),
            Dogru_Bilen=('kazanan ati bIldi mi', lambda x: (x == 'yes').sum())
        ).reset_index()

        race_stats['Bonus_Puan'] = np.where(
            race_stats['Dogru_Bilen'] > 0,
            race_stats['Toplam_Yorumcu'] / race_stats['Dogru_Bilen'],
            0
        )

        data = data.merge(race_stats[['Race_ID', 'Bonus_Puan']], on='Race_ID', how='left')

        data['Race_Bonus'] = np.where(
            data['kazanan ati bIldi mi'] == 'yes',
            data['Bonus_Puan'],
            0
        )

        data['Raw_Score'] = data['Raw_Score'] + data['Race_Bonus']

        # -------------------------------------------------
        # BAYESÇİ DENGELEME
        # -------------------------------------------------
        C = data['Raw_Score'].mean()
        m = 20

        commentator_stats = data.groupby('Yorumcu')['Raw_Score'].agg(['mean', 'count']).reset_index()
        commentator_stats.columns = ['Yorumcu', 'Ortalama_Weight', 'Tahmin_Sayisi']

        commentator_stats['Global_Bayesian_Rating'] = (
            (commentator_stats['Tahmin_Sayisi'] / (commentator_stats['Tahmin_Sayisi'] + m)) *
            commentator_stats['Ortalama_Weight']
            + (m / (commentator_stats['Tahmin_Sayisi'] + m)) * C
        )

        commentator_stats['Guven_Skoru'] = np.log1p(commentator_stats['Tahmin_Sayisi'])
        commentator_stats['Final_Skor'] = (
            commentator_stats['Global_Bayesian_Rating'] *
            commentator_stats['Guven_Skoru']
        )

        commentator_stats = commentator_stats.sort_values(by='Final_Skor', ascending=False)

        # -------------------------------------------------
        # ANA TABLO
        # -------------------------------------------------
        data = data.merge(
            commentator_stats[['Yorumcu', 'Global_Bayesian_Rating', 'Final_Skor']],
            on='Yorumcu',
            how='left'
        )

        data['Weight'] = data['Raw_Score']

        # -------------------------------------------------
        # KAYDET
        # -------------------------------------------------
        with pd.ExcelWriter(output_file_path, engine='openpyxl') as writer:
            data.to_excel(writer, sheet_name="Tum_Yarislar", index=False)
            commentator_stats.to_excel(writer, sheet_name="Yorumcu_Ranking", index=False)

        print(f"\nBitti → {output_file_path}")
        print("\nEn Güvenilir Uzmanlar:")
        print(commentator_stats.head(10))

    except Exception as e:
        print(f"Hata: {e}")

if __name__ == "__main__":
    main()
