using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Threading.Tasks;
using System.Drawing;
using System.Windows.Forms;
namespace Project__Compiler_2025
{
    class Main_Interface : Form
    {
        private Button[] buttons;
        private Label[] labels;
        private GroupBox groupBox1;

        public Main_Interface()
        {
            StartPosition = FormStartPosition.CenterScreen;
                buttons = new Button[2]; // مصفوفة للأزرار
                labels = new Label[8]; // مصفوفة للتسميات
                groupBox1 = new GroupBox();

            // إعداد الأزرار
            string[] buttonTexts = { "خروج", "دخول" };
            for (int i = 0; i < buttons.Length; i++)
            {
                buttons[i] = new Button
                {
                    BackColor = SystemColors.Highlight,
                    Font = new Font("Traditional Arabic", 13.8F, FontStyle.Bold),
                    ForeColor = SystemColors.ButtonHighlight,
                    Size = new Size(120, 43),
                    Location = new Point(108 + (i * 271), 485), // حساب الموقع
                    Text = buttonTexts[i],
                    UseVisualStyleBackColor = false
                    
                };
                buttons[i].Click += Function;
                Controls.Add(buttons[i]);
            }

            // إعداد التسميات
            string[] labelTexts = {
                "مشروع بناء مترجم للغة برمجة بالعربية",
                "مشروع فصل   مقدم كجزء من  متطلبات مقرر نظرية مترجمات  ",
                "المستوئ الرابع",
                "مدرس المقرر",
                "د/ خالد الكحسه",
                "2025",
                "سهام امين علي عبده الورافي",
                "ختام محمد علي قايد عباس"
            };

            for (int i = 0; i < labels.Length; i++)
            {
                labels[i] = new Label
                {
                    AutoSize = true,
                    Font = new Font("Times New Roman", i < 2 ? 18F : 12F, FontStyle.Bold),
                    //Location = new Point(95, 60 + (i * 60)), // حساب الموقع
                    Text = labelTexts[i]
                };
                Controls.Add(labels[i]);
            }
            labels[0].Location = new Point(125, 20);
            labels[0].ForeColor = SystemColors.Highlight;
            labels[1].Location = new Point(70, 79);
            labels[2].Location = new Point(265, 127);
            labels[3].Location = new Point(275, 326);
            labels[4].Location = new Point(266, 375);
            labels[5].Location = new Point(295, 423);
            labels[6].Location = new Point(263, 50);
            labels[7].Location = new Point(22, 50);
           

            // إعداد GroupBox
            groupBox1.Controls.AddRange(new Control[] { labels[6], labels[7] });
            groupBox1.Controls.Add(labels[7]);
            groupBox1.Font = new Font("Arial", 12F);
            groupBox1.ForeColor = SystemColors.Highlight;
            groupBox1.Location = new Point(82, 164);
            groupBox1.Size = new Size(468, 115);
            groupBox1.Text = "اعداد الطالبتان";
            Controls.Add(groupBox1);

            // إعداد النموذج
            ClientSize = new Size(596, 577);
            Text = "Main_Interface";
        }

        void Function(object s, EventArgs e)
        {
            Button b = (Button)s;
            switch(b.Text)
            {
                case "دخول":
               InterFace__Compiler C = new InterFace__Compiler();
               C.Show();
                    break;

                case "خروج":
                    Application.Exit();
                    break;
            }


        }

    }
}
