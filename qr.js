ObjC.import('Cocoa');
ObjC.import('CoreImage');
function run(argv) {
  if (argv.length !== 2) throw new Error('URL en uitvoerpad nodig');
  const message = $.NSString.stringWithString(argv[0]);
  const filter = $.CIFilter.filterWithName('CIQRCodeGenerator');
  filter.setValueForKey(message.dataUsingEncoding($.NSUTF8StringEncoding), 'inputMessage');
  filter.setValueForKey('M', 'inputCorrectionLevel');
  const image = filter.outputImage.imageByApplyingTransform($.CGAffineTransformMakeScale(9, 9));
  const rep = $.NSBitmapImageRep.alloc.initWithCIImage(image);
  const png = rep.representationUsingTypeProperties($.NSPNGFileType, $({}));
  if (!png.writeToFileAtomically(argv[1], true)) throw new Error('PNG schrijven mislukt');
}
