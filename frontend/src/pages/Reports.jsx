import React, { useState, useEffect } from 'react'
import { FileText, Download, Database, BarChart3, PieChart, TrendingUp, AlertCircle } from 'lucide-react'
import toast from 'react-hot-toast'
import jsPDF from 'jspdf'
import 'jspdf-autotable'
import * as XLSX from 'xlsx'

const Reports = () => {
  const [datasets, setDatasets] = useState([])
  const [selectedDataset, setSelectedDataset] = useState('')
  const [format, setFormat] = useState('pdf')
  const [generating, setGenerating] = useState(false)
  const [reportData, setReportData] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchDatasets()
  }, [])

  const fetchDatasets = async () => {
    try {
      setLoading(true)
      const response = await fetch('http://localhost:8000/api/ml/report-datasets/')
      const data = await response.json()
      setDatasets(data.datasets || [])
      if (data.datasets && data.datasets.length > 0) {
        setSelectedDataset(data.datasets[0].id)
      }
    } catch (error) {
      console.error('Error fetching datasets:', error)
      toast.error('Failed to load datasets')
    } finally {
      setLoading(false)
    }
  }

  const generateReport = async () => {
    if (!selectedDataset) {
      toast.error('Please select a dataset')
      return
    }

    setGenerating(true)
    toast.loading('Generating comprehensive report...', { id: 'report-gen' })

    try {
      const response = await fetch('http://localhost:8000/api/ml/generate-report/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          dataset_id: selectedDataset
        })
      })

      const data = await response.json()
      
      if (!data.success) {
        throw new Error(data.error || 'Failed to generate report')
      }

      setReportData(data)
      
      const timestamp = new Date().toISOString().split('T')[0]
      const filename = `${selectedDataset}-report-${timestamp}`
      
      if (format === 'pdf') {
        generatePDFReport(data, filename)
      } else {
        generateExcelReport(data, filename)
      }
      
      toast.success(`${format.toUpperCase()} report generated successfully!`, { id: 'report-gen' })
    } catch (error) {
      console.error('Report generation error:', error)
      toast.error(`Failed to generate report: ${error.message}`, { id: 'report-gen' })
    } finally {
      setGenerating(false)
    }
  }

  const generatePDFReport = (data, filename) => {
    const doc = new jsPDF()
    let yPos = 20
    
    // Title
    doc.setFontSize(20)
    doc.text('Dataset Analysis Report', 20, yPos)
    yPos += 15
    
    doc.setFontSize(12)
    doc.text(`Dataset: ${data.dataset_info.name}`, 20, yPos)
    yPos += 10
    doc.text(`Generated: ${new Date().toLocaleDateString()}`, 20, yPos)
    yPos += 20
    
    // Dataset Overview
    doc.setFontSize(16)
    doc.text('Dataset Overview', 20, yPos)
    yPos += 10
    
    doc.setFontSize(11)
    doc.text(`Total Rows: ${data.dataset_info.total_rows.toLocaleString()}`, 20, yPos)
    yPos += 8
    doc.text(`Total Columns: ${data.dataset_info.total_columns}`, 20, yPos)
    yPos += 8
    doc.text(`Missing Values: ${data.dataset_info.missing_values}`, 20, yPos)
    yPos += 8
    doc.text(`Duplicates: ${data.dataset_info.duplicates}`, 20, yPos)
    yPos += 8
    doc.text(`Memory Usage: ${data.dataset_info.memory_usage}`, 20, yPos)
    yPos += 15
    
    // Column Analysis
    doc.setFontSize(16)
    doc.text('Column Analysis', 20, yPos)
    yPos += 10
    
    doc.setFontSize(11)
    doc.text(`Numerical Columns: ${data.column_analysis.numerical_columns}`, 20, yPos)
    yPos += 8
    doc.text(`Categorical Columns: ${data.column_analysis.categorical_columns}`, 20, yPos)
    yPos += 15
    
    // Column Details (simplified)
    doc.setFontSize(14)
    doc.text('Column Details:', 20, yPos)
    yPos += 10
    
    doc.setFontSize(9)
    data.column_analysis.column_details.slice(0, 10).forEach(col => {
      if (yPos > 270) {
        doc.addPage()
        yPos = 20
      }
      doc.text(`${col.name} (${col.type}): ${col.missing_count} missing, ${col.unique_values} unique`, 20, yPos)
      yPos += 6
    })
    
    yPos += 10
    
    // Target Analysis
    if (data.target_analysis && data.target_analysis.column) {
      if (yPos > 250) {
        doc.addPage()
        yPos = 20
      }
      
      doc.setFontSize(16)
      doc.text('Target Analysis', 20, yPos)
      yPos += 10
      
      doc.setFontSize(11)
      doc.text(`Target Column: ${data.target_analysis.column}`, 20, yPos)
      yPos += 8
      doc.text(`Balance Ratio: ${data.target_analysis.balance_ratio}`, 20, yPos)
      yPos += 15
    }
    
    // Model Performance
    if (Object.keys(data.model_results).length > 0) {
      if (yPos > 200) {
        doc.addPage()
        yPos = 20
      }
      
      doc.setFontSize(16)
      doc.text('Model Performance', 20, yPos)
      yPos += 10
      
      doc.setFontSize(11)
      Object.entries(data.model_results).forEach(([model, metrics]) => {
        doc.text(`${model}: ${metrics.accuracy}% accuracy, ${metrics.f1_score}% F1, ${metrics.auc_score}% AUC`, 20, yPos)
        yPos += 8
      })
      
      yPos += 15
    }
    
    // Feature Importance
    if (Object.keys(data.feature_importance).length > 0) {
      if (yPos > 180) {
        doc.addPage()
        yPos = 20
      }
      
      doc.setFontSize(16)
      doc.text('Top Features', 20, yPos)
      yPos += 10
      
      doc.setFontSize(10)
      Object.entries(data.feature_importance).forEach(([feature, importance]) => {
        doc.text(`${feature}: ${importance.toFixed(4)}`, 20, yPos)
        yPos += 6
      })
    }
    
    // Add charts if available
    if (data.charts) {
      Object.entries(data.charts).forEach(([chartName, chartData], index) => {
        doc.addPage()
        doc.setFontSize(16)
        doc.text(chartName.replace('_', ' ').toUpperCase(), 20, 20)
        
        try {
          doc.addImage(chartData, 'PNG', 20, 30, 170, 120)
        } catch (error) {
          console.error(`Error adding chart ${chartName}:`, error)
          doc.setFontSize(12)
          doc.text('Chart could not be displayed', 20, 50)
        }
      })
    }
    
    doc.save(`${filename}.pdf`)
  }

  const generateExcelReport = (data, filename) => {
    const workbook = XLSX.utils.book_new()
    
    // Summary Sheet
    const summaryData = [
      ['Dataset Analysis Report'],
      [`Dataset: ${data.dataset_info.name}`],
      [`Generated: ${new Date().toLocaleDateString()}`],
      [''],
      ['Dataset Overview'],
      ['Metric', 'Value'],
      ['Total Rows', data.dataset_info.total_rows],
      ['Total Columns', data.dataset_info.total_columns],
      ['Missing Values', data.dataset_info.missing_values],
      ['Duplicates', data.dataset_info.duplicates],
      ['Memory Usage', data.dataset_info.memory_usage],
      ['Numerical Columns', data.column_analysis.numerical_columns],
      ['Categorical Columns', data.column_analysis.categorical_columns]
    ]
    
    const summarySheet = XLSX.utils.aoa_to_sheet(summaryData)
    XLSX.utils.book_append_sheet(workbook, summarySheet, 'Summary')
    
    // Column Details Sheet
    const columnData = [
      ['Column Details'],
      [''],
      ['Column', 'Type', 'Missing Count', 'Unique Values', 'Mean', 'Std', 'Min', 'Max'],
      ...data.column_analysis.column_details.map(col => [
        col.name,
        col.type,
        col.missing_count,
        col.unique_values,
        col.mean || '',
        col.std || '',
        col.min || '',
        col.max || ''
      ])
    ]
    
    const columnSheet = XLSX.utils.aoa_to_sheet(columnData)
    XLSX.utils.book_append_sheet(workbook, columnSheet, 'Column Details')
    
    // Model Performance Sheet
    if (Object.keys(data.model_results).length > 0) {
      const modelData = [
        ['Model Performance'],
        [''],
        ['Model', 'Accuracy (%)', 'F1 Score (%)', 'AUC Score (%)'],
        ...Object.entries(data.model_results).map(([model, metrics]) => [
          model,
          metrics.accuracy,
          metrics.f1_score,
          metrics.auc_score
        ])
      ]
      
      const modelSheet = XLSX.utils.aoa_to_sheet(modelData)
      XLSX.utils.book_append_sheet(workbook, modelSheet, 'Model Performance')
    }
    
    // Feature Importance Sheet
    if (Object.keys(data.feature_importance).length > 0) {
      const featureData = [
        ['Feature Importance'],
        [''],
        ['Feature', 'Importance'],
        ...Object.entries(data.feature_importance).map(([feature, importance]) => [
          feature,
          importance
        ])
      ]
      
      const featureSheet = XLSX.utils.aoa_to_sheet(featureData)
      XLSX.utils.book_append_sheet(workbook, featureSheet, 'Feature Importance')
    }
    
    // Statistical Summary Sheet
    if (data.statistical_summary && Object.keys(data.statistical_summary).length > 0) {
      const statsData = [
        ['Statistical Summary'],
        [''],
        ['Column', 'Count', 'Mean', 'Std', 'Min', '25%', '50%', '75%', 'Max'],
        ...Object.entries(data.statistical_summary).map(([col, stats]) => [
          col,
          stats.count || '',
          stats.mean || '',
          stats.std || '',
          stats.min || '',
          stats['25%'] || '',
          stats['50%'] || '',
          stats['75%'] || '',
          stats.max || ''
        ])
      ]
      
      const statsSheet = XLSX.utils.aoa_to_sheet(statsData)
      XLSX.utils.book_append_sheet(workbook, statsSheet, 'Statistics')
    }
    
    XLSX.writeFile(workbook, `${filename}.xlsx`)
  }

  const selectedDatasetInfo = datasets.find(d => d.id === selectedDataset)

  if (loading) {
    return (
      <div className="max-w-4xl mx-auto space-y-6">
        <div className="mb-8">
          <h1 className="text-3xl font-bold text-gray-900 mb-2">Report Generator</h1>
          <p className="text-gray-600">Generate comprehensive dataset analysis reports</p>
        </div>
        <div className="flex justify-center items-center h-64">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
        </div>
      </div>
    )
  }

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900 mb-2">Report Generator</h1>
        <p className="text-gray-600">Generate comprehensive dataset analysis reports with charts and ML insights</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Dataset Selection */}
        <div className="lg:col-span-1">
          <div className="bg-white p-6 rounded-lg shadow-md">
            <h3 className="text-lg font-semibold mb-4 flex items-center">
              <Database className="w-5 h-5 mr-2" />
              Select Dataset
            </h3>
            
            {datasets.length === 0 ? (
              <div className="text-center py-8">
                <AlertCircle className="w-12 h-12 text-gray-400 mx-auto mb-4" />
                <p className="text-gray-500">No datasets available</p>
                <p className="text-sm text-gray-400 mt-2">Upload and clean datasets first</p>
              </div>
            ) : (
              <div className="space-y-3">
                {datasets.map((dataset) => (
                  <label key={dataset.id} className="flex items-start space-x-3 p-3 border rounded-lg hover:bg-gray-50 cursor-pointer">
                    <input
                      type="radio"
                      name="dataset"
                      value={dataset.id}
                      checked={selectedDataset === dataset.id}
                      onChange={(e) => setSelectedDataset(e.target.value)}
                      className="mt-1"
                    />
                    <div className="flex-1">
                      <div className="font-medium">{dataset.name}</div>
                      <div className="text-sm text-gray-500">
                        {dataset.rows.toLocaleString()} rows × {dataset.columns} columns
                      </div>
                      <div className="text-xs text-blue-600 mt-1">
                        Status: {dataset.status}
                      </div>
                    </div>
                  </label>
                ))}
              </div>
            )}
          </div>

          {/* Format Selection */}
          <div className="bg-white p-6 rounded-lg shadow-md mt-6">
            <h3 className="text-lg font-semibold mb-4">Export Format</h3>
            <div className="grid grid-cols-2 gap-3">
              <button
                onClick={() => setFormat('pdf')}
                className={`p-4 border rounded-lg text-center transition-colors ${
                  format === 'pdf' 
                    ? 'border-red-500 bg-red-50 text-red-700' 
                    : 'border-gray-300 hover:bg-gray-50'
                }`}
              >
                <FileText className="w-6 h-6 mx-auto mb-2" />
                <div className="font-medium">PDF</div>
                <div className="text-xs text-gray-500">With Charts</div>
              </button>
              
              <button
                onClick={() => setFormat('excel')}
                className={`p-4 border rounded-lg text-center transition-colors ${
                  format === 'excel' 
                    ? 'border-green-500 bg-green-50 text-green-700' 
                    : 'border-gray-300 hover:bg-gray-50'
                }`}
              >
                <BarChart3 className="w-6 h-6 mx-auto mb-2" />
                <div className="font-medium">Excel</div>
                <div className="text-xs text-gray-500">Multi-Sheet</div>
              </button>
            </div>
          </div>
        </div>

        {/* Report Preview & Generation */}
        <div className="lg:col-span-2">
          <div className="bg-white p-6 rounded-lg shadow-md">
            <h3 className="text-lg font-semibold mb-4">Report Preview</h3>
            
            {selectedDatasetInfo ? (
              <div className="space-y-4">
                <div className="bg-blue-50 p-4 rounded-lg">
                  <h4 className="font-medium text-blue-800 mb-2">{selectedDatasetInfo.name}</h4>
                  <div className="grid grid-cols-2 gap-4 text-sm">
                    <div>
                      <span className="text-blue-600">Rows:</span> {selectedDatasetInfo.rows.toLocaleString()}
                    </div>
                    <div>
                      <span className="text-blue-600">Columns:</span> {selectedDatasetInfo.columns}
                    </div>
                  </div>
                </div>
                
                <div className="border-2 border-dashed border-gray-300 rounded-lg p-6">
                  <div className="text-center mb-4">
                    <PieChart className="w-12 h-12 text-gray-400 mx-auto mb-2" />
                    <h4 className="font-medium text-gray-700">Comprehensive Analysis Report</h4>
                    <p className="text-sm text-gray-500">{format.toUpperCase()} Format</p>
                  </div>
                  
                  <div className="grid grid-cols-2 gap-4 text-sm">
                    <div className="space-y-2">
                      <div className="font-medium text-gray-700">Dataset Analysis:</div>
                      <ul className="space-y-1 text-gray-600 text-xs">
                        <li>• Dataset overview & statistics</li>
                        <li>• Column analysis & data types</li>
                        <li>• Missing values & duplicates</li>
                        <li>• Data quality assessment</li>
                      </ul>
                    </div>
                    
                    <div className="space-y-2">
                      <div className="font-medium text-gray-700">ML Insights:</div>
                      <ul className="space-y-1 text-gray-600 text-xs">
                        <li>• Model performance comparison</li>
                        <li>• Feature importance ranking</li>
                        <li>• Target variable analysis</li>
                        <li>• Correlation analysis</li>
                      </ul>
                    </div>
                  </div>
                  
                  <div className="mt-4 p-3 bg-yellow-50 rounded border-l-4 border-yellow-400">
                    <div className="font-medium text-yellow-800 text-sm">Charts Included:</div>
                    <div className="text-xs text-yellow-700 mt-1">
                      Missing values, Data types, Target distribution, Correlation matrix, Feature distributions, Model performance, Feature importance
                    </div>
                  </div>
                </div>
                
                <button
                  onClick={generateReport}
                  disabled={generating || !selectedDataset}
                  className="w-full bg-gradient-to-r from-blue-600 to-purple-600 text-white py-4 px-6 rounded-lg hover:from-blue-700 hover:to-purple-700 disabled:opacity-50 transition-all flex items-center justify-center space-x-2 font-medium"
                >
                  {generating ? (
                    <>
                      <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-white"></div>
                      <span>Generating Report...</span>
                    </>
                  ) : (
                    <>
                      <Download className="w-5 h-5" />
                      <span>Generate Full Report</span>
                    </>
                  )}
                </button>
              </div>
            ) : (
              <div className="text-center py-12">
                <Database className="w-16 h-16 text-gray-300 mx-auto mb-4" />
                <p className="text-gray-500">Select a dataset to preview report</p>
              </div>
            )}
          </div>
          
          {/* Report Features */}
          <div className="bg-gradient-to-r from-green-50 to-blue-50 p-6 rounded-lg mt-6">
            <h3 className="text-lg font-semibold text-gray-800 mb-4 flex items-center">
              <TrendingUp className="w-5 h-5 mr-2" />
              Report Features
            </h3>
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <div className="font-medium text-gray-700 mb-2">Data Analysis:</div>
                <ul className="space-y-1 text-gray-600">
                  <li>• Complete dataset overview</li>
                  <li>• Statistical summaries</li>
                  <li>• Data quality metrics</li>
                  <li>• Column-wise analysis</li>
                </ul>
              </div>
              <div>
                <div className="font-medium text-gray-700 mb-2">ML Insights:</div>
                <ul className="space-y-1 text-gray-600">
                  <li>• Multi-model performance</li>
                  <li>• Feature importance</li>
                  <li>• Target analysis</li>
                  <li>• Correlation insights</li>
                </ul>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

export default Reports