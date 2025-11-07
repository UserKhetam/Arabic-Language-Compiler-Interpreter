using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Threading.Tasks;
using System.IO;
using System.Drawing;
using System.Windows.Forms;
using System.Runtime.InteropServices;

namespace Project__Compiler_2025
{
    class InterFace__Compiler : Form
    {

        [DllImport("MyCompiler.dll", CallingConvention = CallingConvention.Cdecl)]
        public static extern IntPtr AnalyzeText(string inputText);
        
        
        TextBox textBox;
        MenuStrip Main;
        ToolStripMenuItem[] ToolStrip = new ToolStripMenuItem[10]; // تعديل الطول إلى 6
        string[] ToolsName = { "File", "Analysiss",/* "AnalysissText", "SaveResult",*/ "New", "Open", "Save", "Save as", "Close", "Exit" };
        string FilePath = ""; // لتخزين مسار الملف الحالي

        public InterFace__Compiler()
        {
            Text = "Compiler_Khetam_Seham";
            Size = new Size(600, 500);
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = Color.SteelBlue;

             // إضافة TextBox
            textBox = new TextBox
            {
                Multiline = true,
                //Dock = DockStyle.Fill,
                Size = new Size(400, 300), // تعيين حجم معين
                Location = new Point(10, 30), // تعيين الموقع
                Font = new Font("Arial", 12),
                Visible = false, // جعله غير مرئي عند البدء
              ScrollBars = ScrollBars.Vertical // إضافة شريط تمرير عمودي
            };
            Controls.Add(textBox);
        

            Main = new MenuStrip
            {
                 RightToLeft = RightToLeft.No,
                 BackColor = Color.SkyBlue,
                Font = new Font("Arial", 12, FontStyle.Bold)
            };
            
            Controls.Add(Main);

            for (int i = 0; i < ToolStrip.Length; i++) // تعديل الشرط إلى i < ToolStrip.Length
            {
                ToolStrip[i] = new ToolStripMenuItem(ToolsName[i]);
                if (i == 0 ||i==1 || i == 9) // إضافة العناصر إلى القائمة المنسدلة فقط لعنصر "File"
                {
                    Main.Items.Add(ToolStrip[i]);
                }

                else if (i == 2 || i == 3)
                    {
                         ToolStrip[1].DropDownItems.Add(ToolStrip[i]);
                    }
                else
                {
                    ToolStrip[0].DropDownItems.Add(ToolStrip[i]); // إضافة العناصر إلى القائمة المنسدلة لعنصر "File"
                }

                ToolStrip[i].Click += FileOperations;
            }

        }

        private void FileOperations(object sender, EventArgs e)
        {
            ToolStripMenuItem clickedItem = (ToolStripMenuItem)sender;

            switch (clickedItem.Text)
            {
                case "New":
                    
                    textBox.Clear(); // مسح المحتوى
                     textBox.Visible = true; // إظهار TextBox عند الضغط على "جديد"
                    FilePath = ""; // إعادة تعيين مسار الملف
                    break;

                case "Open":
                    OpenFile();
                    break;

                case "Save":
                    if (string.IsNullOrEmpty(FilePath))
                    {
                        // إذا لم يكن هناك مسار محفوظ، استخدم "Save as"
                        SaveAsFile();
                    }
                    else
                    {
                        File.WriteAllText(FilePath, textBox.Text); // حفظ المحتوى
                    }
                    break;

                case "Save as":
                    SaveAsFile();
                    break;

                case "Close":
                  CloseTextBox(); // استدعاء دالة الإغلاق
                    break;

                case "AnalysissText":
                   
            OpenFileDialog dialog = new OpenFileDialog();
            dialog.Filter = "Code Files|*.cpp;*.c;*.txt|All Files|*.*";
            if (dialog.ShowDialog() == DialogResult.OK)
            {
                
                textBox.Text = File.ReadAllText(dialog.FileName);
                FilePath = dialog.FileName; // حفظ مسار الملف المفتوح
                textBox.Visible = true; // إظهار TextBox عند فتح ملف
                string code = textBox.Text;
                IntPtr ptr = AnalyzeText(code);
                string result = Marshal.PtrToStringAnsi(ptr);
                MessageBox.Show(" نتيجه التحليل : " + result);
            }

                    break;

                case "Exit":
                    ExitApplication(); // استدعاء دالة الخروج
                    break;
            }
        }

        private void OpenFile()
        {
            using (OpenFileDialog openFileDialog = new OpenFileDialog())
            {
                openFileDialog.Filter = "Text files (*.txt)|*.txt|All files (*.*)|*.*";
                if (openFileDialog.ShowDialog() == DialogResult.OK)
                {
                    textBox.Text = File.ReadAllText(openFileDialog.FileName);
                    FilePath = openFileDialog.FileName; // حفظ مسار الملف المفتوح
                    textBox.Visible = true; // إظهار TextBox عند فتح ملف
                }
            }

        }
        private void Save()
        {
            if (string.IsNullOrEmpty(FilePath))
            {
                SaveAsFile(); // استخدم "Save as" إذا لم يكن هناك مسار محفوظ
            }
            else
            {
                File.WriteAllText(FilePath, textBox.Text); // حفظ المحتوى
            }
        }
       
        private void SaveAsFile()
        {
            using (SaveFileDialog saveFileDialog = new SaveFileDialog())
            {
                saveFileDialog.Filter = "Text files (*.txt)|*.txt|All files (*.*)|*.*";
                if (saveFileDialog.ShowDialog() == DialogResult.OK)
                {
                    File.WriteAllText(saveFileDialog.FileName, textBox.Text); // حفظ المحتوى
                    FilePath = saveFileDialog.FileName; // حفظ مسار الملف
                }
            }
        }
        private void CloseTextBox()
        {
            // تأكيد الإغلاق
            var result = MessageBox.Show("هل ترغب في حفظ التغييرات قبل الإغلاق؟", "تأكيد", MessageBoxButtons.YesNoCancel);
            if (result == DialogResult.Yes)
            {
                Save(); // حفظ المحتوى
                textBox.Visible = false; // إخفاء TextBox
            }
            else if (result == DialogResult.No)
            {
                textBox.Visible = false; // إخفاء TextBox دون حفظ
            }
            // إذا ضغط المستخدم "Cancel"، لا يتم إغلاق TextBox
        }
        private void ExitApplication()
        {
            // تأكيد الخروج
            var result = MessageBox.Show("هل ترغب في الخروج؟", "تأكيد", MessageBoxButtons.YesNo);
            if (result == DialogResult.Yes)
            {
                Close(); // إغلاق التطبيق
            }
        }
    }
}